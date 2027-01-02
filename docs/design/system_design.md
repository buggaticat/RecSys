# Short-video recommender system design

This design describes a hypothetical global short-video feed for a product with one billion registered users. The AWS stack is a reference deployment. Daily activity, latency budgets, and candidate counts are sizing assumptions. The [project plan](../project_plan.md) defines the separate KuaiRand experiments and local benchmarks.

The feed returns a page of eligible videos personalized to the viewer. The system must keep serving during partial failures, incorporate recent behavior between requests, and let the team compare and roll back model versions. Video bytes travel through a separate delivery path.

```text
Interactions → regional ingestion API → Kafka
    ├─→ S3 and Iceberg → batch features → train and evaluate → model registry
    │                                            └─→ video embeddings → vector index
    └─→ Flink → online features ───────────────────────────────────────────┐
                                                                           ↓
Feed request → retrieve → pre-rank → fine-rank → re-rank and return page
    └─→ confirmed impressions and later interactions rejoin ingestion
```

1. [Interaction event ingestion](#1-interaction-event-ingestion)
2. [Data processing and feature generation](#2-data-processing-and-feature-generation)
3. [Offline model training and evaluation](#3-offline-model-training-and-evaluation)
4. [Candidate retrieval](#4-candidate-retrieval)
5. [Pre-ranking and fine ranking](#5-pre-ranking-and-fine-ranking)
6. [Re-ranking and feed serving](#6-re-ranking-and-feed-serving)
7. [Experimentation and rollout](#7-experimentation-and-rollout)
8. [Capacity, reliability, and monitoring](#8-capacity-reliability-and-monitoring)

## 1. Interaction event ingestion

**Online serving** retrieves and ranks videos when a user requests a feed. **Offline processing** uses historical data to train and evaluate models and precompute outputs such as embeddings. **Nearline processing** reacts to events between requests, for example by updating a user's recent watch history. Ingestion supplies the same interaction events to offline and nearline consumers. [Netflix's recommendation architecture](https://netflixtechblog.com/system-architectures-for-personalization-and-recommendation-e081aa94b5d8)

### Capture events and keep item metadata separate

The app logs events it observes, such as impressions, skips, watch duration, and repeat views. The backend can log actions it confirms, such as successful likes, comments, shares, and saves. An event includes `event_id`, `user_id`, `video_id`, `event_type`, and `occurred_at`, with action-specific fields such as `watch_ms` where relevant. The app can batch several events into one HTTP request.

Captions and video summaries belong in the video catalog and can be joined to events by `video_id`. A transactional database such as PostgreSQL can hold current app state, such as whether a user currently likes a video. The event history preserves when each action happened and supports scanning large time ranges for training. Log the `request_id`, `impression_id`, displayed position, and served policy version for confirmed impressions. Link subsequent feedback to the impression when possible, and keep server-side page responses distinct from client-confirmed views.

### Route and accept uploads

```text
App → Regional Application Load Balancer → FastAPI on ECS/Fargate
    → Kafka on Amazon MSK → S3 Sink Connector on MSK Connect → Parquet in S3
```

The app sends batches to one public hostname. With latency-based DNS routing and health evaluation configured, **Route 53** can resolve that hostname to a healthy regional load balancer based on estimated network latency. For example, the app may connect to Singapore or Ireland depending on where the request originates. The **Application Load Balancer** then selects a healthy API instance in the chosen region. [Route 53 latency routing](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-policy-latency.html) · [Load balancer health evaluation](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resource-record-sets-values-latency-alias.html)

The **FastAPI** service accepts `POST /events`, authenticates the request, validates the batch, adds `received_at`, and publishes through a Kafka producer client. It acknowledges the upload after Kafka confirms the writes with the configured replication requirements. If only part of a batch is published before an error, the app can retry with the original event IDs. **ECS** can add copies of the API, **Fargate** runs their containers without server management, and an async Kafka client lets each copy handle other requests while waiting for Kafka. An existing backend can also publish events it already receives. [AWS Fargate](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html)

### Buffer, consume, and store events

- **Kafka on Amazon MSK** keeps a durable event log so the API can accept uploads while a downstream writer falls behind, within Kafka's capacity and retention limits. Using `user_id` as the partition key groups a user's events in one partition within a topic and cluster, as long as the partition mapping stays stable. The log records append order. An offline phone can upload an older watch later, so consumers use `occurred_at` for watch chronology. [Apache Kafka introduction](https://kafka.apache.org/20/getting-started/introduction/) · [Amazon MSK](https://docs.aws.amazon.com/msk/latest/developerguide/what-is-msk.html)
- **Independent consumer groups** track their progress separately. The storage group writes event history, while a nearline group can update recent watch history from the same events. If an upload times out, the sender retries with the same `event_id` so downstream processing can deduplicate it. A genuine repeat view gets a new ID.
- **The Confluent S3 Sink Connector on MSK Connect** consumes events from Kafka and batches them into files in Amazon S3. **Parquet** preserves column types, compresses column data, and lets training jobs read only the columns they need. For example, a watch-history job can scan `user_id`, `video_id`, and `watch_ms` directly. [AWS S3 Sink example](https://docs.aws.amazon.com/msk/latest/developerguide/mkc-S3sink-connector-example.html) · [Confluent connector configuration](https://docs.confluent.io/kafka-connectors/s3-sink/current/configuration_options.html) · [Apache Parquet overview](https://parquet.apache.org/docs/overview/)

### Size the ingestion path

An illustrative load of **one billion events per day** averages about **11,600 events per second**. Size the API and load balancers from peak requests and bytes per second after client batching. Size Kafka and its consumers from peak events and bytes per second.

| Component | Why it is here | If the role is missing |
| --- | --- | --- |
| **App instrumentation and stable event IDs** | Capture what users saw and did, and identify retries. | Missing impressions obscure what users were exposed to. Retries can inflate counts and labels. |
| **Route 53 and regional Application Load Balancers** | Select a region, then distribute each region's traffic across healthy API copies. | The app needs another routing mechanism. A single entry point can add distance, capacity limits, or a regional failure dependency. |
| **FastAPI on ECS/Fargate** | Convert authenticated HTTP uploads into validated Kafka records and scale collectors independently. | An existing API or gateway must take over validation, acknowledgment, and Kafka publishing. |
| **Amazon MSK** | Buffer spikes and let the lake writer and stream processor consume independently. | Storage slowdowns reach the upload path unless another durable buffer absorbs them. |
| **MSK Connect with the S3 Sink Connector** | Batch records into files and move them to the data lake. | A separate consumer must own batching, retries, and offset recovery. |
| **S3 and Parquet** | Preserve the source history and make large column scans practical. | Kafka retention limits historical backfills without another archive. An inefficient format raises scan costs. |

## 2. Data processing and feature generation

The offline pipeline turns raw interaction events into clean tables and training features. The ingestion pipeline lands raw files in S3 first, which is the load-before-transform pattern in **ELT**. The batch job itself follows **ETL**. It reads the raw files, transforms the records, and writes the results to curated tables.

```text
Raw Parquet files in S3 → Spark on EMR → clean_interactions (Iceberg on S3)
    → downstream Spark job → training features
```

Airflow schedules both Spark jobs and starts the feature job once the clean table is ready. The Glue Data Catalog lets the jobs find the Iceberg tables by name. The service choices are an AWS example. Netflix has documented using Spark for heavy ETL and reading ML datasets from Iceberg tables backed by Parquet. [AWS ETL orchestration guide](https://docs.aws.amazon.com/whitepapers/latest/amazon-emr-migration-guide/etl-orchestration.html) · [AWS EMR and Iceberg guide](https://docs.aws.amazon.com/prescriptive-guidance/latest/apache-iceberg-on-aws/working-with-iceberg-in-amazon-emr-spark.html) · [Netflix's ML data infrastructure](https://netflixtechblog.com/supporting-diverse-ml-systems-at-netflix-2d2e6b6d205d)

| Component | Why it is needed | If the role is missing |
| --- | --- | --- |
| **Raw Parquet files in Amazon S3** | Preserve the original events so a batch can be rebuilt after a failure or a change to the processing logic. | Once Kafka's retention window expires, historical inputs may be unavailable for a rebuild. |
| **Apache Airflow on Amazon MWAA** | Schedules batches, tracks dependencies, and retries failed jobs. | Another process has to coordinate runs and recovery. A downstream job could start with stale or missing inputs. |
| **Apache Spark on Amazon EMR** | Spark distributes reads, deduplication, joins, and aggregations across workers. EMR runs the workers. | A single-machine job can run out of memory or miss its processing window. |
| **Apache Iceberg on Amazon S3** | Groups Parquet files into tables. A successful commit publishes a snapshot that readers can use consistently. | With plain file writes, the pipeline has to manage which files form a complete output. Readers can pick up a partially written batch. |
| **AWS Glue Data Catalog** | Gives jobs a shared way to look up tables such as `clean_interactions` and find their metadata. | Each job needs another way to locate the table and resolve its metadata. |

### Follow one watch event through the batch

1. A user watches a video at 10:02. The ingestion pipeline lands the watch event in raw Parquet files in S3.
2. Airflow starts a Spark job for the next batch of uploads. Spark reads the relevant files in parallel, deduplicates retries by `event_id`, and joins video metadata by `video_id` where needed.
3. Spark commits the cleaned records to `clean_interactions`. Airflow starts the feature job once the clean output is ready.
4. The feature job builds `watches_last_24h` for a 10:10 impression. The 10:02 watch contributes if it was available to the system before the impression. This keeps later actions and events that arrived after the impression out of that training feature.

### Process new data incrementally

Read new upload windows and revisit the affected event-time windows when late events arrive. Use `occurred_at` for the feature's time window and check when the event became available for the training impression. Make reruns safe so repeated input or a retried batch leaves the same clean result and does not double-count watch events. Processing new data and affected windows bounds the work per run as the raw history grows.

### Keep request-time features fresh

| Component | Why it is here | If the role is missing |
| --- | --- | --- |
| **Amazon Managed Service for Apache Flink** | Read Kafka continuously, maintain bounded user histories and item counters, and recover stream state from checkpoints. | A watch can take until the next batch to affect the feed, or the feed service must compute history on each request. |
| **DynamoDB online feature tables** | Fetch compact, materialized user and item features by ID using regional point reads and bounded batched lookups. | Serving must scan or aggregate event data on the request path, or fall back to older features. |
| **Versioned feature definitions in Git and replay checks in CI** | Give Spark and Flink the same feature names, units, cutoffs, and defaults, and test them on identical event sequences. | Training and serving can generate different values for the same feature and silently degrade model quality. |

Flink partitions state by the relevant key, such as user for recent watches or video for recent popularity. It deduplicates within a bounded retry window and publishes current feature values with a version and freshness timestamp. Define how long to wait for late events and route later corrections through a batch reconciliation. Publish replaceable snapshots with a stable write ID and guard older writes, so replay after a checkpoint does not increment an online count twice. The feed API checks freshness at read time and applies a defined default. Batch backfills also retain the time at which input was available to serving. [Flink checkpointing](https://docs.aws.amazon.com/managed-flink/latest/java/how-fault.html) · [DynamoDB conditional and batch operations](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html)

## 3. Offline model training and evaluation

The pipeline starts with point-in-time features and observed labels. It ends with an evaluated, versioned artifact. A ranker training row contains user, video, and context features available before exposure, plus labels observed afterward, such as long view and like. The retrieval model uses user–video positives and sampled negatives. Sampled negatives supply a contrast for training, while confirmed impressions carry observed outcomes.

| Component | Why it is here | If the role is missing |
| --- | --- | --- |
| **Spark on EMR, Iceberg snapshots, and S3 data shards** | Pin the source snapshot and split dates, then export versioned Parquet inputs so a rerun reads the same rows. | New arrivals or table updates can silently change a baseline comparison. |
| **Airflow on Amazon MWAA** | Start a training job after the inputs pass validation. Submit evaluation after training succeeds and reconnect to existing jobs on retry using a stable run ID. | Manual sequencing can mix unrelated data and model versions or start duplicate jobs. |
| **SageMaker AI Training Jobs with PyTorch** | Run repeatable neural training containers on dedicated CPU or GPU workers. Keep CPU baselines as explicit comparisons. | Training compute competes with ETL or serving, or jobs depend on a manually maintained environment. |
| **S3 checkpoints and model artifacts** | Save the model and optimizer state during training, then publish the final weights, model configuration, and feature schema separately. | Interrupted jobs restart from scratch. Serving has no stable bundle to load. |
| **SageMaker AI Processing or Spark evaluation job** | Score candidate and baseline on identical, later impressions and publish a versioned results report. Use distributed aggregation when evaluation volume calls for it. | A model can advance on a training metric even as ranking quality falls for later users or items. |
| **SageMaker AI Model Registry** | Record the artifact, dataset snapshot, code revision, metrics, and approval status. Provide the exact version serving can select. | Deployments can pick up mutable files or lose the data and evidence that led to approval. |

Use chronological train, validation, and test splits. Pin the acceptance criteria on validation. For the local benchmark, evaluate Recall@100 for retrieval and nDCG@5 and grouped AUC for logged-impression ranking. Keep standard and randomized exposure results separate and keep randomized data out of training and model selection, as set out in the [project plan](../project_plan.md). In production, compare recent traffic slices, including new videos and users with little history, on the same evaluation data and follow offline approval with the online controls in section 7.

Start with one worker when it meets the training window. When data-parallel training is the right fit, shard examples across workers and use PyTorch DistributedDataParallel to synchronize gradients. Track data loading, GPU utilization, and training-step time before adding workers. Store checkpoints under a unique run path and restore a complete checkpoint on retry. Large embedding tables may call for sharding the model as well as the examples. [Iceberg time travel](https://iceberg.apache.org/docs/latest/spark-queries/) · [SageMaker training data](https://docs.aws.amazon.com/sagemaker/latest/dg/model-access-training-data.html) · [SageMaker checkpointing](https://docs.aws.amazon.com/sagemaker/latest/dg/model-checkpoints.html) · [PyTorch distributed training](https://docs.pytorch.org/docs/stable/generated/torch.nn.parallel.DistributedDataParallel.html) · [SageMaker model approvals](https://docs.aws.amazon.com/sagemaker/latest/dg/model-registry-approve.html)

## 4. Candidate retrieval

Retrieve roughly 1,000 unique candidates in the worked scenario. The goal is high recall under a deadline. The fine ranker can only score the videos retrieval supplies. YouTube's published design illustrates the split between broad candidate generation and more expensive ranking. [YouTube recommendation architecture](https://research.google/pubs/deep-neural-networks-for-youtube-recommendations/)

| Component | Why it is here | If the role is missing |
| --- | --- | --- |
| **Two-tower PyTorch model** | Precompute video embeddings and encode the user once per request from online features. Use a small SageMaker real-time endpoint for the user tower. | Scoring each viewer against the full video catalog with the ranker is too expensive for the assumed request budget. |
| **EMR batch job and incremental embedding worker on ECS** | Build a complete index for a new model version and add newly eligible videos between full builds. The video tower can use content metadata when interaction history is sparse. | New uploads wait for the next full rebuild or depend entirely on a popularity source. |
| **Amazon OpenSearch Service with Faiss HNSW** | Search sharded video embeddings with approximate nearest neighbors, using the same similarity as training. Apply indexed filters such as market and language where appropriate. | Serving must scan vectors or use simpler candidate sources, which limits online personalization or raises latency. |
| **Regional popularity and fresh-video lists in DynamoDB** | Provide candidates for users with little history, new items, and requests where vector search times out. Spark or Flink can maintain the lists. | Sparse histories and an ANN outage can leave the feed underfilled. |
| **Candidate orchestration in the regional ECS feed service** | Query sources in parallel with deadlines and per-source budgets. Merge, deduplicate, enforce retrieval eligibility, and keep source identifiers for analysis. | A slow source can block the whole request, or a high-volume source can crowd out the others. |

Publish the user tower and video index as a compatible pair with the model ID, index ID, embedding dimension, and similarity function. Build the replacement index beside the live one from a catalog snapshot, replay later catalog changes, and verify coverage, ANN recall against exact search, and tail latency before exposing it. Carry deletions and eligibility changes through catalog updates and through the final serving check. Keep the previous compatible pair for rollback. The local prototype compares content-vector HNSW with exact top-100 on the same Pure vectors and eligible catalog. It uses a separate two-tower model for pre-ranking. See the [local pipeline plan](../project_plan.md#end-to-end-pipeline). [Two-tower retrieval reference](https://docs.cloud.google.com/architecture/implement-two-tower-retrieval-large-scale-candidate-generation) · [OpenSearch HNSW and filtering](https://docs.opensearch.org/latest/vector-search/filter-search-knn/efficient-knn-filtering/)

## 5. Pre-ranking and fine ranking

In the worked scenario, a cheap pass reduces about 1,000 candidates to 200 before a richer model runs. The pre-ranker protects the compute budget. The fine ranker predicts outcomes such as long view and combines its predictions into a score for each remaining video.

| Component | Why it is here | If the role is missing |
| --- | --- | --- |
| **CPU pre-ranker on ECS/Fargate** | A small PyTorch model uses cheap features and retrieval scores. It can learn to preserve the fine ranker's top results across candidate sources. | The fine ranker must score more candidates, or retrieval must reduce its candidate budget and may lose relevant videos. |
| **Batched feature reader in the feed service with DynamoDB** | Fetch user context once and load candidate features in bounded batches. Fetch expensive features only for survivors. Use versioned schemas and explicit missing-value defaults. | Per-candidate calls can overwhelm the store, and a few slow reads can dominate page latency. |
| **Fine ranker on a SageMaker real-time endpoint** | Run a PyTorch model that uses session history and user–video features. Score the candidates as a batch per request. Start with the smallest CPU or GPU configuration that meets the measured workload and scale the endpoint independently. | Serving uses cheaper scores and loses the benefit of features and interactions that only the fine model can use under the request budget. |
| **Scoring fallback in the ECS feed service** | Keep the pre-rank ordering available when the fine endpoint is slow and track how often it is used. | A fine-rank timeout can remove the entire page or exhaust the request deadline. |

Use the same feature order, transforms, and defaults in training and serving. Audit pre-ranker retention of the fine ranker's top items, quality by source and video age, and end-to-end latency at several candidate budgets. Compare the cascade against scoring all candidates on replay samples before enabling it. For the KuaiRand experiment, keep the score based on the long-view head so the additional like head can be evaluated as a controlled training change. [Pre-ranking research and benchmark choices](../research/reading_list.md#3-pre-ranking-and-cascades) · [SageMaker real-time inference](https://docs.aws.amazon.com/sagemaker/latest/dg/realtime-endpoints.html)

## 6. Re-ranking and feed serving

The fine ranker gives each video a score. Re-ranking chooses a whole page, for example 10 videos, while enforcing eligibility and limiting repeated creators or near-duplicates. The feed API returns video metadata and playback references. The client logs an impression when it actually displays a video.

| Component | Why it is here | If the role is missing |
| --- | --- | --- |
| **Deterministic page selection in the ECS feed service** | Walk score-ordered candidates, deduplicate, apply a creator cap, and fill the page from eligible backups. A greedy pass is easy to test and has bounded work. | The top scores can produce a repetitive page even when each video is relevant on its own. |
| **Catalog eligibility projection in DynamoDB and final policy check** | Enforce removal, visibility, and market or viewer restrictions immediately before response. Carry policy freshness and exclude candidates when their required eligibility cannot be verified. | A stale index, cached page, or fallback can return a video that is no longer eligible. |
| **ElastiCache for Valkey and an opaque cursor** | Store short-lived page and seen-ID state. A session and page key allows a retried request to reuse the page; each reuse goes through the current eligibility check. | Pagination retries can reshuffle items and show duplicates, or every page needs to rebuild session history from a slower store. |
| **Regional feed API on ECS/Fargate behind the ALB** | Own authentication, stage deadlines, fallback choice, experiment context, and the page response format. | Clients would need to coordinate multiple services and could apply different ranking and filtering rules. |
| **S3 media origin and Amazon CloudFront** | Deliver separately prepared video segments close to users so playback traffic does not consume recommendation API capacity. | The feed API or a central origin bears media throughput and extra distance to viewers. |

Accept a request with viewer context and an optional cursor. Apply a deadline to each stage, return the best eligible page available, and record the versions and fallback path used. If session state expires, start a new page sequence with recent history when available. If personalization is unavailable, use an eligible regional feed. Relax soft diversity rules in a declared order when needed to fill a short page. Eligibility checks apply to every path. [ElastiCache Multi-AZ and failover](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/AutoFailover.html) · [CloudFront video delivery](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/on-demand-video.html)

## 7. Experimentation and rollout

Offline evaluation is the first gate. A serving canary checks whether the new deployment behaves under real traffic. A randomized experiment estimates how the recommendation change affects users. Use all three for a substantive change to the ranking policy.

| Component | Why it is here | If the role is missing |
| --- | --- | --- |
| **Stable experiment assignment in the feed service, configured through AWS AppConfig** | Hash a stable viewer ID and experiment ID into a control or treatment bucket. Store the assignment before choosing a model or policy and use the same assignment across requests and regions. | Users can switch treatments between requests, which contaminates the comparison. |
| **Decision and exposure logs through Kafka and S3** | Record assignment, model and index versions, position, and fallback choice. Join confirmed impressions and feedback by impression ID to distinguish assigned users from actually exposed users. | Offline analysis cannot reliably tell which policy produced the observed behavior. |
| **Airflow and Spark on EMR for analysis** | Compare the experiment at its unit of assignment, usually the user. Use a predefined primary metric, guardrails, duration, and uncertainty calculation. Check the actual assignment split against the planned split. | Traffic imbalance, repeated requests from the same user, and changes to success criteria can make a reported lift misleading. |
| **Versioned deployment and AWS AppConfig rollout with CloudWatch alarms** | Warm the new models and index, then activate a compatible bundle for a small cohort. Advance in steps with checkpoints and keep the old bundle ready. | An incompatible model or expensive feature change can affect all traffic before there is a chance to detect it. |
| **Shadow evaluation in the feed service** | Score a sampled copy of real requests under a separate resource budget. Compare latency, score distributions, missing features, and eligibility without changing the returned page. | The canary becomes the first time the new bundle sees realistic input and traffic patterns. |

Choose a primary metric such as long views per assigned viewer, with hides, reports, unwanted repeats, and tail latency as guardrails. Log the planned policy and the policy actually served when fallbacks occur. Use latency, error, and saturation alarms to halt a canary. Roll back its configuration to the previous compatible bundle, including the retriever and index together when their version changes. Business-metric decisions use the experiment data and its predefined decision rule. [AppConfig gradual deployments and rollback](https://docs.aws.amazon.com/appconfig/latest/userguide/deploying-feature-flags.html) · [Recommendation experiment references](../research/reading_list.md)

## 8. Capacity, reliability, and monitoring

### Worked sizing scenario

These are planning inputs. Measure the workload per market and use load tests to choose actual deployment sizes.

| Input or calculation | Illustrative value | What it sizes |
| --- | --- | --- |
| Active viewers and page requests | 200 million daily active viewers × 10 requests per day = 2 billion page requests per day | Compute demand from active traffic rather than registered users. |
| Feed traffic | About 23,000 requests per second on average, about 93,000 at a 4× peak | Regional feed capacity, request concurrency, and failover headroom. |
| Event traffic | 5 observed events per page on average gives 10 billion events per day, about 116,000 per second average and 463,000 per second at a 4× peak | Kafka brokers, partitions, sink throughput, and replay capacity. |
| Event payload | At 750 bytes per event, about 347 MB/s peak payload ingress and 7.5 TB/day before compression and replication | Network and storage budget. Measure serialized sizes and the actual replication overhead. |
| Collector request load | At 20 events per upload on average, peak event traffic implies about 23,000 uploads per second | Collector and load balancer scaling. Confirm the batch-size distribution with instrumentation. |
| Ranking load | Up to about 93 million cheap scores and 18.6 million fine scores per second at peak if every request scores 1,000 and 200 candidates | Model batch throughput and cost. Profile per-instance capacity and adjust the candidate counts against quality. |
| Vector storage | 100 million active videos × 128 dimensions × 4 bytes = 51.2 GB of raw vectors for one copy | Add the graph, metadata, replicas, and simultaneous old and new indexes. Benchmark memory and query capacity per region. |

An illustrative **150 ms service-side p95** goal can start with per-request deadlines of 15 ms for context and session state, 35 ms for retrieval, 25 ms for pre-ranking and its reads, 45 ms for fine ranking and its reads, 20 ms for final selection and response, and 10 ms of headroom. These are allocated deadlines, with actual end-to-end p95 and p99 measured under load. Client network and video startup have their own measurements.

Example service-level objectives are **99.9% of valid feed requests return an eligible page** over a rolling 30-day window and **95% of accepted watch events update online features within 5 seconds** of their Kafka append. Count eligible fallback pages toward availability and report the fallback rate separately so the team can see drops in personalization.

### Keep the feed available and detect failures

| Component | Why it is here | If the role is missing |
| --- | --- | --- |
| **Multi-AZ regional deployment with Route 53 failover** | Spread feed tasks, Kafka brokers, and serving data services across zones. Prepare alternate regions with warm compatible model and index versions and enough headroom for their failover load. | A zone failure can remove serving or ingestion, and redirected traffic can overload the remaining region. |
| **MSK Replicator and permitted S3 replication plus tested restore procedures** | Recover durable data and consumers across regions where data placement permits. Measure recovery time and tolerated data loss from actual replication lag and restore drills. | A regional loss can strand event history, offsets, or artifacts needed for recovery. |
| **ECS Service Auto Scaling and SageMaker endpoint scaling** | Adjust capacity by request load, queueing, and model saturation while keeping warm capacity for predictable spikes. | Static sizing handles only the traffic it was sized for, and cold capacity can arrive after the latency budget is already breached. |
| **Timeouts, concurrency limits, and bounded retries in application code** | Contain failing dependencies, preserve headroom, and prefer lower-cost eligible fallbacks for overloaded requests. | Retries and blocked calls can amplify a local failure into broader resource exhaustion. |
| **OpenTelemetry instrumentation and CloudWatch** | Connect sampled request traces with service metrics and alarms. Track p50/p95/p99, error and fallback rates, Kafka lag, checkpoint age, feature freshness, empty candidates, index age, and model resource use by region and version. | A healthy HTTP status can hide stale recommendations, and slow dependencies are hard to isolate. |
| **IAM, KMS, and coordinated retention and deletion workflows** | Restrict access to logged identities, encrypt data, and propagate permitted retention or deletion changes through raw data, features, and serving state. | More systems can read or retain interaction data than the design intends, and stale derived copies can survive corrections. |

Keep regional stream ownership explicit. Cross-region replication is asynchronous and can repeat records around failover. Recover consumers with measured lag, deduplicate by stable IDs, and rebuild nearline state or use a freshness-checked fallback while it catches up. Stage a test for each failure path, including loss of the vector index, slow online feature reads, a delayed lake writer, and a regional traffic shift. Verify the feed still meets eligibility requirements and that operators can distinguish a degraded feed from a healthy one. [OpenSearch Multi-AZ](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/managedomains-multiaz.html) · [MSK Replicator](https://docs.aws.amazon.com/msk/latest/developerguide/msk-replicator.html) · [ECS autoscaling](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-autoscaling-targettracking.html) · [OpenTelemetry on AWS](https://docs.aws.amazon.com/xray/latest/devguide/xray-services-adot.html)
