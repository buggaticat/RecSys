# Making 7,583 Chinese short-video captions readable in English: one-time batch translation options and honest display (checked 24 December 2026)

Scope note for the report writer. All prices, model versions and licences below were read from the linked pages on 24 December 2026 unless marked "unverified". "Local check" means something measured on the test laptop or on the read-only caption file, with no text sent anywhere. No caption was translated, no model was downloaded, and no caption text left the machine during this research. Money is in US dollars.

Measured size of the job (local check on `video_text.csv`, the joined file built from the CC BY 4.0 supplement at [Zenodo record 18159199](https://zenodo.org/records/18159199)):

| Quantity | Value |
|---|---|
| Videos / with caption / empty caption | 7,583 / 7,498 / 85 |
| Caption characters (Unicode code points) | 311,033 total; mean 41.5; median 36; p90 72; p99 127; max 852; 21 captions over 200 characters, 4 over 500 |
| Cover texts | 944 non-empty, 9,750 characters |
| **Total characters to translate** | **320,783** (the brief's 400,000 to 600,000 was an overestimate; costs below use the measured figure and show a 600,000 upper bound where it matters) |
| Chinese (CJK) characters in captions | 216,708 |
| Hashtags | 15,899 occurrences in 6,475 captions; 6,958 distinct; 94,593 characters (30% of all caption characters); the 597 most frequent distinct tags cover half of all occurrences |
| @mentions | 3,114 in 1,697 captions; 52,370 characters; 2,974 carry an account ID in the form `@name(O12345)` |
| Captions that are only hashtags and mentions | 521 |
| Free text left after removing hashtags and mentions | 147,450 characters |
| Captions with emoji | 489 |
| Distinct caption strings | 7,452 of 7,498 |

Laptop (local check): AMD Ryzen 9 7940HS, 8 cores / 16 threads, 15.2 GB RAM, integrated graphics only. Ollama 0.40.25 is already installed with `qwen2.5:7b` (4.7 GB) and `gemma4:e4b` (9.6 GB) already pulled.

## Open translation models that run locally: which are credible for Chinese to English in late 2026?

### Takeaway
The credible local choice is Tencent's Hy-MT3 family (released 24 November 2026, Apache-2.0, official GGUF files of 1.35 GB for the 1.8B model and 5.15 GB for the 7B model), run through the Ollama already on the laptop. The older classics are either weak on slang (opus-mt, NLLB), non-commercial (NLLB), or gated and heavier (TranslateGemma); all local small models trail frontier hosted models on slang.

### Cited Findings

Tencent Hunyuan / Hy-MT line (four generations in 16 months):
- Hy-MT3 was open-sourced on 24 November 2026 in 1.8B, 7B and 30B-A3B sizes, each with FP8 and GGUF repositories; it covers 102 languages including Chinese and English, has an 8,192-token context, and the vendor recommends temperature 0.7, top_p 0.6, top_k 20, repetition_penalty 1.05 with no system prompt — [Hy-MT3 README](https://raw.githubusercontent.com/Tencent-Hunyuan/Hy-MT3/main/README.md)
- The Hy-MT3 Hugging Face repositories carry the tag `license:apache-2.0` and are not gated; `Hy-MT3-1.8B-Q4_K_M.gguf` is 1.35 GB and `Q8_0` is 1.91 GB; the unquantized safetensors file is 3.58 GB — [Hugging Face metadata for tencent/Hy-MT3-1.8B-GGUF](https://huggingface.co/api/models/tencent/Hy-MT3-1.8B-GGUF?blobs=true), [tencent/Hy-MT3-1.8B](https://huggingface.co/api/models/tencent/Hy-MT3-1.8B?blobs=true)
- Hy-MT3-7B GGUF files: `IQ2` 3.87 GB, `Q4_K_M` 5.15 GB, `Q8_0` 8.73 GB, Apache-2.0 — [Hugging Face metadata for tencent/Hy-MT3-7B-GGUF](https://huggingface.co/api/models/tencent/Hy-MT3-7B-GGUF?blobs=true)
- The model card gives a one-line Ollama command, `ollama run hf.co/tencent/Hy-MT3-1.8B-GGUF:Q4_K_M`, and a CPU-only llama.cpp example (`-ngl 0`) using a standard llama.cpp build with no special patch mentioned; the GGUF architecture name is `hunyuan-dense` — [Hy-MT3-1.8B-GGUF model card](https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF)
- The prompt template for Chinese to or from another language is a one-line Chinese instruction ("translate the following text into {target language}, output only the result, no explanation") followed by the source text; separate templates exist for terminology pairs, a "Background Information" block, style, delimiter preservation and structured data (JSON/XML with keys and placeholders kept) — [Hy-MT3 README](https://raw.githubusercontent.com/Tencent-Hunyuan/Hy-MT3/main/README.md)
- Vendor quality claims for Hy-MT3 (not independently verified): versus Hy-MT2, mistranslations down 43%, omissions or additions down 74%, instruction-following errors down 40%; the 1.8B model "outperforms" iFlytek Translator, Microsoft Translator and Qwen-MT-Flash on general translation; the 30B-A3B model "approaches" GPT-6.1-Sol and Gemini-4-Argon; Google Translate and DeepL are not in the comparison; no CPU speed or memory figures are published — [Hy-MT3 README](https://raw.githubusercontent.com/Tencent-Hunyuan/Hy-MT3/main/README.md)
- Hy-MT2 (21 May 2026, Apache-2.0) is the previous generation; its GGUF repo lists Q4_K_M at 1.13 GB — [Hy-MT2-1.8B-GGUF model card](https://huggingface.co/tencent/Hy-MT2-1.8B-GGUF)
- Hy-MT2 paper numbers (vendor-run, automatic metrics only, FLORES-200 Chinese↔other, XCOMET-XXL): Hy-MT2-1.8B 84.26, Hy-MT2-7B 89.45, Gemini 3.1 Pro 90.30, Microsoft Translator 82.95, Doubao Translator 80.92. Quantization cost: 1.8B Q4_K_M loses 2.0 points on FLORES and 5.9 on the instruction-following benchmark; 7B Q4_K_M loses 0.16 and 8.0 — [Hy-MT2 technical report, arXiv 2605.22064](https://arxiv.org/html/2605.22064)
- HY-MT1.5 (30 December 2025; 1.8B and 7B) and the original Hunyuan-MT-7B (1 September 2025) have no licence tag in their Hugging Face metadata — [HY-MT1.5-1.8B metadata](https://huggingface.co/api/models/tencent/HY-MT1.5-1.8B?blobs=true), [Hunyuan-MT-7B metadata](https://huggingface.co/api/models/tencent/Hunyuan-MT-7B?blobs=true)
- Hunyuan-MT-7B is under the "Tencent Hunyuan Community License Agreement", whose territory is worldwide "excluding the territory of the European Union, United Kingdom and South Korea", which bans using the model or its outputs to improve other AI models, and which requires a separate licence above 100 million monthly active users; Tencent claims no rights in outputs — [Hunyuan-MT-7B License.txt](https://huggingface.co/tencent/Hunyuan-MT-7B/blob/main/License.txt)

Google TranslateGemma (January 2026):
- Built on Gemma 3 in 4B, 12B and 27B sizes for 55 languages; licence tag `gemma`; the Hugging Face repo is gated (`gated: manual`, login and acceptance of Google's terms required); weights are 8.6 GB unquantized for 4B — [translategemma-4b-it model card](https://huggingface.co/google/translategemma-4b-it), [metadata](https://huggingface.co/api/models/google/translategemma-4b-it?blobs=true)
- WMT24++ scores from the model card (MetricX lower is better / COMET higher is better): 4B 5.32 / 81.6; 12B 3.60 / 83.5; 27B 3.09 / 84.4. The card lists difficulty with "nuance, sarcasm, and figurative language" as a limitation — [translategemma-4b-it model card](https://huggingface.co/google/translategemma-4b-it)
- Ollama's public library has a `translategemma` entry with downloads of 3.3 GB, 8.1 GB and 17 GB — [ollama.com/library/translategemma](https://ollama.com/library/translategemma)
- In the WMT26 organisers' pre-test of open-weight models (English into 12 languages, LLM-judged), Qwen3.5-397B and Gemma-4-31B scored highest (82.9 and 80.3); TranslateGemma-27B appears at the bottom of that table (67.1 as extracted; the row alignment in the PDF text is uncertain) — [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/)

Older dedicated models:
- Helsinki-NLP `opus-mt-zh-en`: CC-BY-4.0, Marian architecture, weights dated 17 July 2020, about 0.31 GB, 36.1 BLEU on the Tatoeba test set; the `translation` pipeline shown on the card no longer exists in transformers v5 — [opus-mt-zh-en model card](https://huggingface.co/Helsinki-NLP/opus-mt-zh-en), [metadata](https://huggingface.co/api/models/Helsinki-NLP/opus-mt-zh-en?blobs=true)
- NLLB-200 distilled 600M: CC-BY-NC-4.0, 2.46 GB; the card describes it as a research model not released for production — [metadata](https://huggingface.co/api/models/facebook/nllb-200-distilled-600M?blobs=true), [NLLB model card](https://huggingface.co/facebook/nllb-200-distilled-600M/blob/main/README.md)
- MADLAD-400 3B: Apache-2.0, 11.76 GB safetensors with GGUF files of 0.97 to 1.65 GB in the same repo — [metadata](https://huggingface.co/api/models/google/madlad400-3b-mt?blobs=true)
- On Chinese social-media text, NLLB-3.3B was the weakest of 22 systems (slang success 23.5% versus 77.7% for the best), and Hunyuan-MT-7B (51.6%) was level with Google Translate (53.6%) — [CSM-MTBench, arXiv 2601.22931](https://arxiv.org/html/2601.22931)
- In WMT23 Chinese→English human evaluation, both NLLB variants ranked in the bottom clusters (ranks 13–16 and 14–16 of 16) — [WMT23 findings](https://aclanthology.org/2023.wmt-1.1/)

Small general-purpose language models:
- Qwen3-4B has an official Apache-2.0 GGUF (Q4_K_M 2.5 GB) — [Qwen3-4B-GGUF metadata](https://huggingface.co/api/models/Qwen/Qwen3-4B-GGUF?blobs=true)
- On Chinese social posts, small general models were clearly worse than large ones: Qwen3-1.7B 34.9% slang success, Qwen3-4B 43.4%, Gemma3-4B 47.1%, versus GPT-5 77.7% — [CSM-MTBench](https://arxiv.org/html/2601.22931)
- In WMT26 human evaluation, off-the-shelf small open models sat near the bottom in every direction shown (for example English→Korean: Gemma 4 4B rank 16–18, Qwen 3.5 9B rank 29 of 29; English→Thai: GPT OSS 20B rank 28, Qwen 3.5 9B rank 27 of 31) — [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/)

Installation on Windows with Python 3.13 (PyPI checked 24 December 2026):
- `ollama` 0.6.5 is a pure-Python wheel (`py3-none-any`), MIT — [PyPI ollama](https://pypi.org/project/ollama/)
- `llama-cpp-python` 0.3.38 is published on PyPI as a source distribution only (one file, no Windows wheel), so `pip install` needs a C/C++ build toolchain — [PyPI llama-cpp-python](https://pypi.org/project/llama-cpp-python/)
- `ctranslate2` 4.9.4 has a `cp313-win_amd64` wheel (MIT), and supports OPUS-MT/Marian, NLLB, M2M-100 and MADLAD-400 — [PyPI ctranslate2](https://pypi.org/project/ctranslate2/), [CTranslate2 README](https://github.com/OpenNMT/CTranslate2)
- `torch` 2.16.0 has a `cp313-win_amd64` wheel; `transformers` 5.27.1 is pure Python and needs Python 3.11+ — [PyPI torch](https://pypi.org/project/torch/), [PyPI transformers](https://pypi.org/project/transformers/)
- Hy-MT3 through transformers needs version 5.6.0 or later with `trust_remote_code=True` (that is, running code from the model repository) — [Hy-MT3 README](https://raw.githubusercontent.com/Tencent-Hunyuan/Hy-MT3/main/README.md)

Speed on CPU:
- CTranslate2's published CPU benchmark for an OPUS-MT model (English→German, 4 threads, Xeon Platinum 8275CL): 696 tokens/s with int8 at 516 MB RAM, versus 147 tokens/s for plain transformers — [CTranslate2 README](https://github.com/OpenNMT/CTranslate2)
- Blog-level CPU-only reports for llama.cpp (mixed quality, not individually verified): 1–2B models at Q4 "20+ tokens/s" on a laptop; a Ryzen 7 PRO 6850U laptop at about 18 tokens/s on a 3.8B model and 8 tokens/s on a 7B model at Q4_K_M — [It's FOSS CPU-only test](https://itsfoss.com/testing-local-llms-without-gpu), [laptop limits write-up](https://kubaik.github.io/run-llms-locally-on-laptops-real-limits/)

### Inferences
- Ranking of local options for this job: (1) Hy-MT3-7B Q4_K_M if an overnight run is acceptable; (2) Hy-MT3-1.8B Q4_K_M or Q8_0 for a same-afternoon run; (3) the already-pulled `qwen2.5:7b` as a zero-download baseline; (4) TranslateGemma 4B/12B if the Gemma terms and gating are acceptable; (5) opus-mt-zh-en only as a speed baseline. NLLB and MADLAD are not worth the dependency: the evidence above puts NLLB last on exactly this kind of text.
- Time estimate on this laptop (extrapolated from the blog numbers above, one caption per request, about 75 prompt tokens and 40 output tokens per item across 8,442 items, so roughly 0.63M prompt tokens and 0.34M output tokens): Hy-MT3-1.8B Q4 about 3 to 5 hours; Hy-MT3-7B Q4 about 12 to 18 hours and about 6 GB of RAM; opus-mt-zh-en through CTranslate2 about 10 to 30 minutes. A 100-caption timing run would replace these guesses in five minutes.
- Because Ollama is already installed, the local route adds no installer and no required Python package (the HTTP endpoint on `localhost:11434` can be called with the standard library; the `ollama` client is an optional pure-Python convenience). `llama-cpp-python` should be avoided on this machine because it would need a compiler.
- Whether Ollama 0.40.25 loads the `hunyuan-dense` GGUF architecture was not tested (no downloads were allowed). The model card's own Ollama command suggests it does; if it fails, the fallbacks are llama.cpp's prebuilt Windows binaries or the transformers route (larger download, runs repository code).
- Licences and a public repository: Apache-2.0 (Hy-MT2, Hy-MT3, MADLAD, Qwen) and CC-BY-4.0 (opus-mt) are unproblematic. NLLB's CC-BY-NC forbids commercial use of the model; this demo is non-commercial, but the status of outputs is unclear and the repo would then carry a non-commercial dependency, so it is simpler to avoid. The original Hunyuan-MT-7B licence excludes the EU, UK and South Korea; this does not apply to Hy-MT2/3, so use the newer models.
- Use a small prompt-format test before a full run: the vendor's sampling defaults are not deterministic; for a reproducible file set temperature to 0 (or a fixed seed) and accept slightly stiffer output.

### Gaps
- No independent human evaluation of Hy-MT3 exists yet (it was released one month ago, after WMT26). Its predecessor topped WMT25 automatic rankings but scored considerably lower with human judges (see the quality section), so the vendor claims should be discounted.
- No published CPU tokens-per-second figure for any Hy-MT model; the time estimates above are extrapolations.
- Licence of the already-installed `qwen2.5:7b` was not re-checked today (believed Apache-2.0; unverified).
- No evidence was found for any local model specifically on Kuaishou-style captions with hashtags; the closest benchmark uses Xiaohongshu posts and targets five non-English languages.

## Paid services: what would the whole job cost at current official prices?

### Takeaway
Every option costs between nothing and about $25; price is not a deciding factor. The classic translation APIs are free at this volume (Google 500,000 characters a month, Azure 2 million, DeepL API Free 500,000), and a frontier language model through a batch API costs roughly $0.15 to $13 depending on tier.

### Cited Findings

Character-priced translation services (job = 320,783 characters):

| Service | Official price | Whole job | Source |
|---|---|---|---|
| Google Cloud Translation, NMT (Basic or Advanced) | First 500,000 characters per month free (applied as a $10 monthly credit, shared between editions, no rollover); then $20 per million | **$0** inside the free allowance; list value 0.320783 × $20 = $6.42. At 600,000 characters in one month: 0.1 × $20 = $2.00 | [Cloud Translation pricing](https://cloud.google.com/translate/pricing) |
| Google Cloud "Translation LLM" | $10 per million input characters plus $10 per million output characters | Input 0.320783 × $10 = $3.21; output estimated 0.9–1.2M English characters = $9–$12; total about **$12–$15** | [Cloud Translation pricing](https://cloud.google.com/translate/pricing) |
| Microsoft Azure Translator | F0 tier: 2 million characters free per month. S1 pay-as-you-go standard text: $10 per million ("S1 Characters", effective 1 May 2025) | **$0** on F0; on S1 0.320783 × $10 = $3.21 | [Azure Translator pricing](https://azure.microsoft.com/en-us/pricing/details/translator/) (prices masked in the fetched copy), [Azure Retail Prices API](https://prices.azure.com/api/retail/prices?$filter=contains(productName,'Translat')) |
| DeepL API Free | Up to 500,000 characters per month at no cost | **$0** | [DeepL support: API Free](https://support.deepl.com/hc/en-us/articles/360021200939-DeepL-API-Free) (as reported by search; page itself returned 403) |
| DeepL API Pro | Monthly base fee plus per-character usage; third-party listings give $5.49 per month plus $25 per million (unverified on DeepL's own page) | $5.49 + 0.320783 × $25 = **$13.51** | [G2 listing](https://www.g2.com/products/deepl-api/pricing), [Metronome index](https://metronome.com/pricing-index/deepl-api) |

Token-priced language model APIs. Assumptions (estimates, because counting tokens with a provider's tokenizer would mean sending the captions out): source text 0.26–0.42M tokens (1.0–1.5 tokens per Chinese character; Anthropic notes its newer tokenizer produces about 30% more tokens); 8,442 items in batches of 25 gives about 338 requests × 350 instruction tokens = 0.12M, plus about 20 tokens per item for IDs, keys and category = 0.17M; so **input ≈ 0.7M tokens**. Output: about one token per source character plus 12 tokens per item of JSON = **≈ 0.5M tokens**. A conservative case of 1.0M in / 1.0M out covers retries and reasoning tokens. Batch prices are half of standard at all three providers.

| Model | Standard price per million tokens (in / out) | Planning case 0.7M / 0.5M: standard → batch | Conservative 1.0M / 1.0M: standard → batch |
|---|---|---|---|
| Claude Haiku 5.5 | $0.10 / $0.50 | $0.32 → $0.16 | $0.60 → $0.30 |
| Claude Sonnet 5.6 | $2 / $10 | $6.40 → $3.20 | $12.00 → $6.00 |
| Claude Opus 5.6 | $4 / $20 | $12.80 → $6.40 | $24.00 → $12.00 |
| Claude Fable 5.2 | $8 / $40 | $25.60 → $12.80 | $48.00 → $24.00 |
| OpenAI gpt-6-luna | $0.10 / $0.50 | $0.32 → $0.16 | $0.60 → $0.30 |
| OpenAI gpt-5.4-nano | $0.20 / $1.25 | $0.77 → $0.38 | $1.45 → $0.73 |
| OpenAI gpt-5.4-mini | $0.75 / $4.50 | $2.78 → $1.39 | $5.25 → $2.63 |
| OpenAI gpt-6.1-terra | $1 / $5 | $3.20 → $1.60 | $6.00 → $3.00 |
| OpenAI gpt-6.2-sol | $2 / $10 | $6.40 → $3.20 | $12.00 → $6.00 |
| OpenAI gpt-6.3-astra | $8 / $40 | $25.60 → $12.80 | $48.00 → $24.00 |
| Gemini 2.5 Flash-Lite | $0.10 / $0.40 | $0.27 → $0.14 | $0.50 → $0.25 |
| Gemini 3.1 Flash-Lite | $0.25 / $1.50 | $0.93 → $0.46 | $1.75 → $0.88 |
| Gemini 3.5 Flash-Lite | $0.30 / $2.50 | $1.46 → $0.73 | $2.80 → $1.40 |
| Gemini 3.8 Flash (until 31 Dec 2026) | $0.75 / $3.75 | $2.40 → $1.20 | $4.50 → $2.25 |
| Gemini 3.8 Flash (from 1 Jan 2027) | $1.50 / $7.50 | $4.80 → $2.40 | $9.00 → $4.50 |
| Gemini 3.1 Pro Preview | $2 / $12 | $7.40 → $3.70 | $14.00 → $7.00 |

- Anthropic prices, the 50% Batch API discount, and the statement that the API has no free tier, no free credits for new accounts, and a $5 minimum credit purchase (Max, Ultra and Team plans include monthly API credits) — [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- OpenAI prices and "Batch rates are 50% of Standard"; no free tier listed for text models — [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)
- Gemini prices, 50% batch reduction, free tier for the Flash and Flash-Lite models but not for 3.1 Pro Preview, the scheduled doubling of Gemini 3.8 Flash on 1 January 2027, and free-tier content being used to improve Google products — [Gemini API pricing](https://aistudio.google.com/docs/pricing)
- A real-world warning on reasoning tokens: translating the WMT26 test sets used 2.1M input but 20.6M output tokens with Gemini 3.1 Pro ($251.7) against 2.0M / 4.1M with GPT 5.5 ($133.5); the organisers note cost "scales closely with model performance", from $252 (Gemini) through $83 (Google Translate) to $4 (Tiny Aya) — [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/)

### Inferences
- The cheapest cash outlay is $0 (Azure F0, Google NMT free allowance, DeepL API Free, Gemini free tier, or a local model). The dearest sensible choice, a top-tier model at batch prices, is still about $6 to $13.
- Reasoning ("thinking") tokens are billed as output and can dominate (the WMT26 Gemini ratio was 10 to 1). For 40-character captions reasoning adds little, so run at the lowest effort setting the model allows and watch the first batch's usage before sending the rest. Claude Opus 5.6 and Sonnet 5.6 cannot switch thinking off, so the conservative column is the safer budget for them.
- If @mentions are masked and each distinct hashtag is translated once (see practicalities), the billable text falls to roughly 0.15M characters of free text plus about 7,000 short tags, cutting every figure above by a third or more.
- Translating everything at Google's or Azure's free tier needs a cloud account with a payment card and API enablement; that set-up effort, not the price, is the real cost of those options.

### Gaps
- DeepL's own API price list could not be read (the pricing page renders the API tab with JavaScript and the support article returned 403); the $5.49 + $25 per million figure is from third-party listings.
- Whether Google's $10 monthly credit also offsets "Translation LLM" usage is not stated in the text retrieved.
- Azure's pricing page showed "$-" in the fetched copy; the $10 per million figure comes from Microsoft's public Retail Prices API (region `westus2` row; the US-government regions are $15).
- Token counts are estimates. The exact figure needs the provider's token-counting endpoint, which would send the text out, so it was not run.
- Alibaba's Qwen-MT, Baidu, Youdao and Tencent's hosted translation APIs (likely strong on Chinese slang) were not priced.

## Quality evidence: dedicated translation systems versus large language models on short colloquial text

### Takeaway
Since 2024 the best systems in the main yearly human evaluation (WMT) have been frontier language models, conventional services such as Google Translate now rank in the lower half, and social-media text is the hardest domain; on Chinese social posts specifically, large hosted models translate slang correctly about 78% of the time against about 52–54% for Google Translate and a 7B specialised model. None of this evidence is for Chinese→English on Kuaishou captions, so a small checked sample is still needed.

### Cited Findings

WMT general task (human evaluation by professional annotators):
- WMT23, the last year with Chinese→English: the top cluster was Lan-BridgeMT (82.9) and GPT4-5shot (80.9), ahead of the online commercial systems (ONLINE-W 80.2, ONLINE-B 79.8, ONLINE-A 77.8) and far ahead of NLLB (76.2 and 74.0, ranks 13–16); the human reference itself scored 76.1 and the organisers state that for Chinese→English "the reference translation is worse than the majority of automatic translations". Domains were news, e-commerce, social/user-generated content, speech and manuals — [WMT23 findings](https://aclanthology.org/2023.wmt-1.1/)
- WMT24: "the best performing system in general seems to be Claude-3.5-Sonnet (wins in 9 LPs)" of 11 language pairs; the best participant system was Unbabel-Tower70B; speech was hardest with news, literary and social similar — [WMT24 findings](https://aclanthology.org/2024.wmt-1.1/)
- WMT25: the best system overall was Gemini 2.5 Pro (top cluster in 14 language pairs). Tencent's Shy-hunyuan-MT "placed first for all but one language pair in the automatic rankings", but "human evaluation revealed its performance was considerably lower than that of the top-rated systems"; it was still the best constrained (small, open) system. Human references reached the winning cluster in only 6 of 15 pairs. Source languages were Czech, English and Japanese (no Chinese source) — [WMT25 findings](https://aclanthology.org/2025.wmt-1.22)
- WMT26 (October 2026, 23 pairs, 46 systems): "Social domain was the most challenging" and software strings the easiest. The best system overall was Wayfinder (top cluster in 17 of 23 pairs), then Gemini 3.1 Pro (15), TRIVE (14) and Lumen (13); the top three are built on Gemini, and Lumen is a fine-tuned model under the 20B-parameter constrained limit — [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/)
- WMT26 placement of a conventional service: Google Translate ranked 18–28 of 31 (Czech→Vietnamese), 19–23 (Czech→German), 16–19 (English→German), 16–18 (English→Korean) and 15–17 (English→Thai), while Gemini 3.1 Pro and GPT 5.5 were in or next to the top cluster in each — [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/)
- WMT26 Chinese source (Simplified Chinese→Japanese): human post-edited reference 79.6, Wayfinder 78.1, Gemini 3.1 Pro 75.7, GPT 5.5 75.3, the 9B constrained Qingqiu-MT 73.7, Gemma 4 31B 72.2; that is, the leading systems are within a few points of each other — [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/)
- WMT26 test suites: current systems "show consistent failures on figurative language, genre shifts, and terminological nuance", plus stereotype-driven gender bias and "a marked tendency toward hallucination and semantic detachment from source content", weaknesses that aggregate human scores "largely fail to expose" — [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/)
- No WMT general task since 2023 has included Chinese→English: WMT26 lists English→Simplified Chinese, English→Traditional Chinese and Simplified Chinese→Japanese only — [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/)

Chinese social-media benchmarks:
- CSM-MTBench (January 2026): 1,183 "Fun Posts" and 1,000 short "Social Snippets" from Xiaohongshu, translated by bilingual experts into Spanish, French, Japanese, Korean and Russian (no English); 22 systems. Slang success rate / XCOMET on Fun Posts: GPT-5 77.7 / 85.3; GPT-4o 64.9 / 85.5; Google Translate 53.6 / 81.9; Hunyuan-MT-7B 51.6 / 83.7; Gemma3-4B 47.1 / 78.0; Qwen3-4B 43.4 / 76.9; NLLB-3.3B 23.5 / 65.5 — [CSM-MTBench](https://arxiv.org/html/2601.22931)
- The same paper's conclusions: standard metrics "can look strong while slang translations remain inconsistent"; models often fail to keep tone on short emotional text; emoji and repeated exclamation marks make even simple sentences harder; a prompt reminder that slang is present helps on posts, and few-shot examples plus the surrounding post as context help on short snippets; a two-stage "reason then translate" prompt sometimes invents words or adds content — [CSM-MTBench](https://arxiv.org/html/2601.22931)
- CULTURE-MT (2026), Chinese→English user-generated notes (1,002 notes, 14 verticals): the best model, Gemini 3, reached the top "culturally effective" rating on only 38.3% of notes while being at least "effective" on 90.8%; base Qwen3-8B reached the top rating on 4.1%. Errors named: literal rendering of slang and idioms, missing units, non-standard proper nouns, stiff Chinese-style English; Games and Celebrity News had the highest failure rates — [CULTURE-MT](https://arxiv.org/html/2605.25626)
- CNeo-Bench (2026) on Chinese neologisms: humans 85.6% versus 67.7% for the strongest model on the hardest tier, and an LLM judge sometimes marked correct human definitions wrong — [CNeo-Bench](https://arxiv.org/pdf/2608.28053)
- The MQM-Chat error scheme has a dedicated "Buzzwords or Loanwords Issues" category for mistranslated sayings, new words, internet slang and memes — [MQM-Chat](https://arxiv.org/pdf/2408.16390)
- Xiaohongshu's own in-app translation (January 2025) is reported to be LLM-based precisely because it handles slang such as "YYDS" — [TechNode](https://technode.com/2025/01/20/xiaohongshu-rolls-out-ai-powered-translation-feature-likely-using-gpt-4/)

### Inferences
- Likely failure modes on this dataset, in order of how visible they will be on a card: (1) titles of games, shows and songs rendered literally instead of by their established English names (hashtags such as 王者荣耀, the game published in English as Honor of Kings); (2) internet slang and memes translated word for word; (3) hashtags that are run-together phrases split wrongly or dropped; (4) clickbait fragments without a subject mistranslated because Chinese omits pronouns; (5) added or missing content on very short captions; (6) the model answering or explaining instead of translating; (7) untranslated Chinese left in the output; (8) tone flattened into formal English.
- Checking a sample without fluent Chinese, cheapest first:
  1. Mechanical checks on every row: any CJK character left in the English; output-to-input length ratio outside a sane band; hashtag count and placeholders preserved; emoji preserved; tell-tale phrases ("Here is the translation", "I cannot").
  2. Two-system agreement on a stratified sample of about 200 (by category and length, including the 21 longest): translate with two unrelated systems and read only the pairs that disagree in meaning.
  3. Entity spot-check: the 100 most frequent hashtags cover a large share of occurrences; look each up once (search engine or encyclopedia) and keep a small glossary.
  4. Plausibility against the English category that the dataset already provides (a "Sports / Basketball" card whose caption says nothing sporting is suspect).
  5. An LLM judge marking error spans with severity can rank items for review, but the WMT25 and CNeo-Bench findings above say automatic and LLM-judge scores are biased, so use it to find problems, not to certify quality.
  6. Fifteen minutes from one Chinese-reading friend on 50 items beats all of the above.
- Automatic-metric claims from model vendors (Hy-MT, TranslateGemma) deserve a discount: WMT25 documents a model from the same family topping the automatic ranking while humans ranked it clearly lower.

### Gaps
- No public human evaluation of Chinese→English on short video captions with hashtags was found. The nearest sources are WMT23 (2023 systems), CSM-MTBench (Chinese into five other languages) and CULTURE-MT (synthetic notes, no conventional services tested).
- Current Claude models were not among the organiser-run systems in WMT26 (they appear only inside participant pipelines), so "frontier models are best" is directly evidenced for Gemini 3.1 Pro and GPT 5.5 in 2026 and for Claude 3.5 Sonnet in 2024.
- No evidence on the cheapest hosted tiers (Claude Haiku 5.5, gpt-6-luna, Gemini Flash-Lite) for this text type.
- DeepL was not found in any of the 2025–2026 evaluations read.

## Practicalities: hashtags, mentions, emoji, batching with context, reproducibility and records

### Takeaway
Treat mentions as data to protect, hashtags as a small glossary to translate once, and everything else as short text translated in validated batches with the category as context; cache by source-text hash so the job can resume, and write a manifest naming the model, date, prompt and counts.

### Cited Findings
- The supplement defines `caption` as "the main caption text of the video, including hashtags and mentions" and `show_cover_text` as text on the cover that may be empty — [kuairand.com](https://kuairand.com/)
- Local measurements that drive the design: 30% of caption characters are hashtags; 17% are mentions; 2,974 of 3,114 mentions carry an account ID; 521 captions have no free text; 6,958 distinct hashtags, of which 597 cover half of all uses; 46 captions are duplicates — local check on the file built from [Zenodo record 18159199](https://zenodo.org/records/18159199)
- Hy-MT3 documents templates for supplying terminology pairs, a background-information block, and delimiter or placeholder preservation — [Hy-MT3 README](https://raw.githubusercontent.com/Tencent-Hunyuan/Hy-MT3/main/README.md)
- The WMT26 organisers used a domain-specific prompt for social text and gave human translators screenshots of the original conversations as context — [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/)
- Context and a slang reminder measurably help on Chinese social text, while "reason first" prompting can add content — [CSM-MTBench](https://arxiv.org/html/2601.22931)
- WMT26's software domain required "key and placeholder preservation" in JSON and was the easiest domain for current systems, which supports sending batches as JSON with IDs and placeholders — [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/)
- Anthropic batch results come back asynchronously at half price; batch data is retained for 29 days — [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing), [API and data retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention)
- The project's existing manifest already records `video_text_sha256` for the joined file, which can be the input fingerprint for the translation step — local check (`manifest.json` beside the caption file; data from [Zenodo record 18159199](https://zenodo.org/records/18159199))

### Inferences
- @mentions: do not translate and do not send. Replace each with a placeholder such as `⟦M1⟧` before translation and restore it afterwards (or drop mentions from the displayed English and keep them only in the original view). This keeps account names and IDs on the laptop, removes 52,370 characters from the job, and stops models from mangling handles.
- Hashtags: translate each distinct tag once (6,958 items, in batches with a few example captions for context), store a `hashtag → English` table, and rebuild translated captions from it. This guarantees that the same tag always reads the same, makes a hand-checked glossary of the top 100 feasible, and lets the interface show an English tag chip with the original on hover or toggle. Keep the `#` and render English tags in readable form (`#HonorOfKings`).
- Emoji and punctuation: instruct "keep emoji and line breaks exactly"; verify by comparing the emoji sequence before and after.
- Context: pass the English category path (for example "Film & TV > TV series") with each item and say "these are captions from a Chinese short-video app; slang and titles of games, shows and songs are common; use the established English title when one exists, otherwise translate plainly; do not add explanations". Give five to eight worked examples.
- Batching: for a hosted model, 20 to 30 items per request as a JSON array of `{id, category, text}` with a JSON reply of `{id, en}`; reject any reply whose ID set differs, then retry the missing items singly. For a small local model, one caption per request (small models are unreliable at multi-item JSON; the vendor templates are single-text).
- Cover text: translate as its own item, with the caption as context.
- Empty captions (85): skip; the card falls back to the English topic names it already has.
- Resumable and reproducible: key a JSONL cache on `sha256(source text) + model + prompt version`; skip keys already present; write the final file only after validation passes (the project rule is to publish outputs only after validation and never mix artifacts from different runs). Sort the output by `video_id`.
- Record in a manifest: provider and exact model identifier (for a local model the GGUF file name and its SHA-256, and the runtime version); run start and end time in Singapore time; the full prompt and its hash; sampling settings and seed; batch size; input file SHA-256; counts of items translated, skipped as empty, retried and failed; the validator results; and the licence and attribution line for the output.
- Output shape: a separate file keyed by `video_id` (`caption_en`, `cover_text_en`, `source_sha256`, `engine`), kept out of Git with the other downloaded and generated data, and joined at serving time. The original Chinese stays untouched in the existing file.
- Determinism: a pinned local model at temperature 0 is close to repeatable on the same runtime; hosted models are not repeatable across time (models are retired and several current models reject non-default sampling settings), so the stored file plus manifest is the reproducible artifact.

### Gaps
- No controlled evidence on the best batch size for translation accuracy; 20 to 30 is a practical choice, not a measured optimum.
- No source was found for how professional localisation handles Chinese hashtags specifically; the glossary approach is reasoned from the data profile.
- Whether hosted models in late 2026 accept a temperature setting varies by model and was not verified per provider.

## Display: how products show machine-translated captions, and what accessibility and internationalization guidance says

### Takeaway
Two patterns dominate: an on-demand "See translation" link (Instagram, TikTok, X's manual mode) and automatic translation with a "Translated from …" label and a "Show original" control (X since 2026, Booking.com, Amazon). Usability guidance says to translate automatically when nearly all content is foreign, which is this demo's case, while always labelling it and keeping the original one click away; W3C guidance requires each language to be marked with `lang`.

### Cited Findings
- Instagram (secondary sources; the official help page was not retrieved): a "See translation" option under captions, comments and bios since 2016, with the target language taken from app settings; extended to Story text in 2021 as a per-story "See Translation" tap — [MacRumors, 2016](https://www.macrumors.com/2016/06/23/instagram-automatic-text-translation-feature/), [Engadget, 2021](https://www.engadget.com/instagram-translate-text-stories-160008406.html)
- TikTok announced translations for captions, video descriptions and text stickers on 21 July 2022 for an initial set of languages including Mandarin; the announcement names no label — [TikTok Newsroom](https://newsroom.tiktok.com/en-us/auto-translations-and-captions)
- TikTok's advertising help states viewers "can always return to the original language by selecting See original" — [TikTok Ads help](https://ads.tiktok.com/help/article/about-captions-and-translations-for-spark-ads)
- X, manual mode: a "Translate post" prompt directly under the post text adds the translation below the original — [X Help Center](https://help.x.com/en/using-x/translate-posts) (as quoted by search; the page returned 403 to direct fetch)
- X, automatic mode (2026): posts are auto-translated by Grok with "Translated from ○○" shown at the top and a "Show original" control; a gear icon turns auto-translation off per language; reports note user frustration with forced translation and accuracy — [GIGAZINE](https://gigazine.net/gsc_news/en/20260331-x-translation-japanese), [Croma Unboxed](https://www.croma.com/unboxed/how-to-turn-off-x-grok-translations), [Social Media Today](https://www.socialmediatoday.com/news/x-formerly-twitter-expands-grok-translations-posts/757620/)
- YouTube shows creator-supplied translated titles and descriptions matched to the viewer's language signals, and a preferred-language setting keeps content in its original language; the help pages describe no viewer-facing "translated" label for titles — [YouTube Help: translated videos](https://support.google.com/youtube/answer/7296123?hl=en), [YouTube Help: preferred language](https://support.google.com/youtube/answer/13339776)
- Xiaohongshu added built-in translation of posts and comments on 18–19 January 2025; users inferred an LLM behind it; a study of 6,723 comments found reactions generally positive with concerns about accuracy, and notes the company's documentation is thin — [TechNode](https://technode.com/2025/01/20/xiaohongshu-rolls-out-ai-powered-translation-feature-likely-using-gpt-4/), [EAMT 2026 paper](https://aclanthology.org/2026.eamt-1.52/)
- Nielsen Norman Group: per-item translate links suit rare foreign content; when foreign content dominates, translate automatically "with a note" such as "Translated from language X" or "Read the original review". Examples: Etsy shows the translation below the original labelled "Translated by Microsoft"; Booking.com labels "Translated by Google" with a "Show original" button; Amazon offers "Translate all reviews to English" followed by "Translated by Amazon" — [NN/g, Translate User-Generated Content](https://www.nngroup.com/articles/translate-user-generated-content/)
- Wikimedia's design system lists disclosure, a label and a disclaimer as components for machine-assisted content, most needed when output "may be mistaken for human-created content" — [Wikimedia Codex: machine assistance](https://doc.wikimedia.org/codex/latest/style-guide/machine-assistance.html)
- A forum thread on a community platform's auto-translation is titled "Highly intrusive and undisclosed Auto-Translation", illustrating the complaint when the toggle is hard to find — [Discourse Meta](https://meta.discourse.org/t/highly-intrusive-and-undisclosed-auto-translation/386985)
- W3C: "Always use a language attribute on the html tag", and "when the page contains content in another language, add a language attribute to an element surrounding that content"; tags follow BCP 47, with `zh-Hans` among the examples — [W3C: Declaring language in HTML](https://www.w3.org/International/questions/qa-html-language-declarations)
- W3C on why: language information lets browsers choose fonts (Chinese, Japanese and Korean share code points but "speakers of these languages expect the glyphs used to vary"), and "assists speech synthesizers and Braille translators to produce usable results"; it also supports styling by `:lang()` and translation tools — [W3C: Why use the language attribute?](https://www.w3.org/International/questions/qa-lang-why)
- WCAG 2.2 Success Criterion 3.1.2 Language of Parts (Level AA): "The human language of each passage or phrase in the content can be programmatically determined", except proper names, technical terms and words of indeterminate language; the sufficient technique is the `lang` attribute — [W3C: Understanding SC 3.1.2](https://www.w3.org/WAI/WCAG22/Understanding/language-of-parts.html)

### Inferences
- For this page every caption is foreign to the intended reader, so follow the NN/g "foreign content dominates" rule: show English by default, in the large type, and do not make a viewer tap "See translation" 10 times.
- Simplest honest design (three small pieces): (1) a quiet line under each caption, "Translated from Chinese · Show original", where the control swaps or reveals the original; (2) one page-level switch "English / 中文" that sets the default for all cards and is remembered; (3) an "About the data" note naming the dataset, its licence, the translation engine, the date, and that translations are automatic and may contain errors.
- Markup: `<html lang="en">`; original text in an element with `lang="zh-Hans"`; translated text needs no extra attribute. Hashtag chips that show both forms should carry `lang` on the Chinese part. Adding `translate="no"` to the original text would stop browser translation tools from re-translating it (standard HTML attribute; not source-checked in this research).
- Name the engine rather than a vague "AI" where space allows ("Machine translation: Hy-MT3-7B, 24 Dec 2026"), mirroring "Translated by Google / Microsoft / Amazon".
- Do not present translated text inside quotation marks or next to a creator name as if the creator wrote it in English; the label does that work.
- Fallbacks: if a translation is missing or failed validation, show the original with its `lang` attribute and the English topic names rather than an empty card.
- The explanation feature of the demo ("because you watched …") should quote the English caption but remain traceable to the original via the same toggle.

### Gaps
- Official help-centre wording for Instagram and for X's automatic mode could not be retrieved (blocked or absent); those entries rest on news coverage.
- TikTok's current consumer-app labels ("See translation", "Always translate") are documented only in third-party guides and the advertising help page.
- Whether Xiaohongshu shows a "see original" control is unverified.
- No formal standard was found that mandates labelling machine translation for a non-commercial demo; the guidance is design practice, not law. Legal disclosure rules for AI-generated text were not researched.

## Licensing and ethics: CC BY 4.0 obligations for translated captions, and sending captions to a third party

### Takeaway
A translation is "Adapted Material" that CC BY 4.0 lets the owner make, store and publish; the conditions (credit, licence link, and a statement that the text was changed by machine translation) apply when the material is shared, which includes a public demo, screenshots and any published translation file. The licence does not cover creators' privacy or publicity rights, which is the reason to keep account handles out of third-party requests and out of the spotlight.

### Cited Findings
- The caption and category supplement is "Kuairand Supplementary Files: Video Captions and Categories" by Chongming Gao, published 6 January 2026, DOI 10.5281/zenodo.18159199, licence CC BY 4.0; it asks users to cite the KuaiRand CIKM 2022 paper (Gao et al., DOI 10.1145/3511808.3557624). The record does not say how captions were collected and has no anonymization notes — [Zenodo record 18159199](https://zenodo.org/records/18159199)
- The main KuaiRand dataset page shows a CC BY-SA 4.0 licence badge, says user and video IDs are re-indexed, and lists no further usage terms — [kuairand.com](https://kuairand.com/)
- CC BY 4.0 defines Adapted Material as material in which the licensed material is "translated, altered, arranged, transformed, or otherwise modified", and grants the right to "produce, reproduce, and Share Adapted Material" — [CC BY 4.0 legal code](https://creativecommons.org/licenses/by/4.0/legalcode.en)
- Conditions, triggered "If You Share the Licensed Material (including in modified form)": identify the creator(s); keep a copyright notice, a licence notice, a disclaimer-of-warranties notice and a link to the material where reasonably practicable; "indicate if You modified the Licensed Material and retain an indication of any previous modifications"; and indicate the licence with its text or link — [CC BY 4.0 legal code, Section 3(a)(1)](https://creativecommons.org/licenses/by/4.0/legalcode.en)
- These may be satisfied "in any reasonable manner based on the medium, means, and context" — [CC BY 4.0 legal code, Section 3(a)(2)](https://creativecommons.org/licenses/by/4.0/legalcode.en)
- No endorsement: nothing in the licence permits implying that the licensor endorses the reuser — [CC BY 4.0 legal code, Section 2(a)(6)](https://creativecommons.org/licenses/by/4.0/legalcode.en)
- An adapter's own licence on the translation "must not prevent recipients of the Adapted Material" from complying with CC BY — [CC BY 4.0 legal code, Section 3(a)(4)](https://creativecommons.org/licenses/by/4.0/legalcode.en)
- Not licensed: moral rights, and "publicity, privacy, and/or other similar personality rights"; third-party rights need separate permission — [CC BY 4.0 legal code, Section 2(b)](https://creativecommons.org/licenses/by/4.0/legalcode.en), [CC FAQ](https://creativecommons.org/faq/)
- Sharing all or a substantial part of a database's contents also triggers the Section 3(a) conditions — [CC BY 4.0 legal code, Section 4](https://creativecommons.org/licenses/by/4.0/legalcode.en)
- Recommended attribution is title, author, source, licence (title optional under 4.0), with adaptations credited in the form "This work, "X", is adapted from …"; where there are many sources a credits page is acceptable — [CC wiki: Recommended practices for attribution](https://wiki.creativecommons.org/wiki/Recommended_practices_for_attribution)

Third-party data handling:
- Google Cloud Translation: Google "does not use the content you send to train and improve" its translation features, and uses it only as necessary to provide the service — [Cloud Translation data usage](https://docs.cloud.google.com/translate/data-usage)
- DeepL free services: DeepL reserves the right to process uploaded content "for a limited period of time to train and improve our neural networks and algorithms"; Pro and API Pro texts are not used for that — [DeepL free-service terms](https://www.deepl.com/en/pro-license?tab=free), [DeepL privacy policy](https://www.deepl.com/en/privacy)
- Gemini API: content sent on the free tier is used to improve Google products — [Gemini API pricing](https://aistudio.google.com/docs/pricing)
- OpenAI API: data sent since 1 March 2023 is not used to train models unless the customer opts in — [OpenAI: your data](https://developers.openai.com/api/docs/guides/your-data)
- Anthropic API: "Retained data is never used for model training without your express permission"; conversation content is not retained by default except for "Covered Models" (Claude Fable and Mythos 5.x and Claude Opus 5.6), which require 30-day retention; batch jobs are retained 29 days — [Anthropic: API and data retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention)
- Hunyuan-MT-7B's licence forbids using the model or outputs to improve other AI models and excludes the EU, UK and South Korea; Hy-MT2 and Hy-MT3 are Apache-2.0 — [Hunyuan-MT-7B License.txt](https://huggingface.co/tencent/Hunyuan-MT-7B/blob/main/License.txt), [Hy-MT3-1.8B-GGUF metadata](https://huggingface.co/api/models/tencent/Hy-MT3-1.8B-GGUF?blobs=true)

### Inferences
- Keeping a translated file privately on the laptop triggers no attribution duty; showing it in a public demo, video, screenshot or repository does. The "About the data" note doubles as the attribution. Suggested wording: "Captions and topic labels: KuaiRand Supplementary Files: Video Captions and Categories (Chongming Gao, 2026), https://doi.org/10.5281/zenodo.18159199, licensed CC BY 4.0. English captions are machine translations made for this demo with [engine, date]; they have not been reviewed by the dataset authors or the video creators and may contain errors."
- If the translated file is ever published (for example as a release asset so reviewers need not re-run the step), ship that same notice with it, keep the original text alongside, and license the file CC BY 4.0. The owner need not publish it; the project already keeps generated data out of Git.
- The supplement (CC BY 4.0) and the main logs (CC BY-SA 4.0 badge) have different licences. Translations derive only from the supplement, but any published artifact that mixes in material adapted from the main dataset would carry the ShareAlike condition. Worth a sentence in the README.
- The captions were written by Kuaishou users, not by the dataset authors. The CC licence covers what the licensor could license; it is silent on creators' privacy. Proportionate care for a public demo: mask @mentions before any third-party call, do not display account IDs, do not make handles searchable, and do not use real handles as "creator" names on cards.
- Sending the masked text of a public CC BY research dataset to a paid API that does not train on inputs is low risk. Avoid free tiers that reserve training rights (Gemini free tier, DeepL free services) if the owner wants a clean statement that "caption text was not contributed to any model's training".
- A fully local model avoids the question entirely, which is its main non-monetary advantage.
- Captions may contain rude or sensitive content; machine translation can soften or sharpen it. The label "may contain errors" and the original-text toggle are the mitigation.

### Gaps
- How the dataset authors obtained the captions and under what terms from Kuaishou is not stated on Zenodo or kuairand.com.
- Whether DeepL's training reservation applies to the API Free plan by name was not confirmed (the terms page covers "Free Services"; DeepL's developer docs say handling may differ between Free and Pro).
- Default retention periods for OpenAI and Google beyond the statements above were not read on first-party pages.
- This is not legal advice; data-protection law in the owner's jurisdiction was not researched.

## Recommendation: the single best-fit approach, its cost in money and time, and the fallback

### Takeaway
Best fit: translate once with a frontier-class hosted language model through its batch API, with mentions masked, hashtags translated once as a glossary and the category as context: about $3 to $13 with a strong model (as little as $0.16 with the cheapest tier), under an hour of machine time and roughly half a day of work. Fallback: Hy-MT3 run locally through the Ollama already on the laptop, free and with nothing leaving the machine, in 3 to 5 hours (1.8B) or overnight (7B), at a lower expected hit rate on slang and titles.

### Cited Findings
- Frontier language models lead human-judged translation in 2024, 2025 and 2026, and conventional services now sit in the lower half — [WMT24 findings](https://aclanthology.org/2024.wmt-1.1/), [WMT25 findings](https://aclanthology.org/2025.wmt-1.22), [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/)
- Social text is the hardest domain, and on Chinese social posts the gap is in slang: 77.7% success for the best large model versus 53.6% for Google Translate and 51.6% for a 7B specialised model — [WMT26 findings](https://aclanthology.org/2026.wmt-main.48/), [CSM-MTBench](https://arxiv.org/html/2601.22931)
- Whole-job price at batch rates: Claude Opus 5.6 about $6.40 (conservative $12), Claude Sonnet 5.6 about $3.20 ($6), Claude Haiku 5.5 about $0.16 ($0.30); the Claude API has a $5 minimum credit purchase and no free tier — [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing) (arithmetic in the paid-services section)
- Comparable alternatives: Gemini 3.1 Pro Preview about $3.70 batch, OpenAI gpt-6.2-sol about $3.20 batch — [Gemini API pricing](https://aistudio.google.com/docs/pricing), [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)
- Local fallback facts: Hy-MT3 is Apache-2.0 with official GGUF builds of 1.35 GB (1.8B) and 5.15 GB (7B) and a documented Ollama command — [Hy-MT3-1.8B-GGUF model card](https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF), [Hy-MT3-7B-GGUF metadata](https://huggingface.co/api/models/tencent/Hy-MT3-7B-GGUF?blobs=true)
- Free conventional fallback: Azure Translator F0 gives 2 million characters a month and Google NMT 500,000, both above the 320,783 needed — [Azure Translator pricing](https://azure.microsoft.com/en-us/pricing/details/translator/), [Cloud Translation pricing](https://cloud.google.com/translate/pricing)
- The laptop has 8 cores, 15.2 GB RAM and Ollama 0.40.25 installed — local check, 24 December 2026

### Inferences
- Why the hosted model is the best fit despite "simple and cheap": the output will not be fully proofread by a fluent Chinese reader, some viewers will read Chinese and will see the original next to the English, and the evidence says the visible errors (slang, game and show titles) are where large models are far ahead. The money is small, the run takes minutes, and the only new dependency is one provider SDK installed as an optional extra plus an API key in an environment variable.
- Which hosted model: any frontier-family model is in the same quality class on the evidence; pick any provider with an existing account. With Anthropic, the tooling's default model is Claude Opus 5.6 (about $6 to $12 for the job at batch prices); Sonnet 5.6 halves that and Haiku 5.5 makes it cents, but there is no published translation evidence for the cheapest tiers, so decide with a 200-caption pilot costing a few cents rather than on price. Run at the lowest reasoning effort.
- Time: about half a day to write and test the preparation step (masking, batching, validation, manifest), minutes to an hour for the batch to return, and an hour to review the validator output and a 200-item sample. Cost ceiling to plan for: $15 including the pilot.
- What it adds: one optional Python dependency, one environment variable for the key, one new CLI preparation step, one output file and manifest outside Git, and a small interface change (label, toggle, `lang` attributes, an "About the data" note).
- Fallback 1 (no account, no spend, no data leaves the laptop, re-runnable by any reviewer): Hy-MT3-7B Q4_K_M overnight, or Hy-MT3-1.8B Q4_K_M in an afternoon, through Ollama's local HTTP endpoint, one caption per request, temperature 0, same masking, glossary, validators and manifest. Expect a readable gist with more literal slang and more title errors. This fits the project's CPU-first, reproducible character and would be the first choice if zero external services is a requirement.
- Fallback 2 (free, fast, conventional): Azure Translator F0 or Google NMT within the free allowance; quality on slang similar to the local 7B model per the benchmark above, and it needs a cloud account with a payment card.
- A cheap way to choose with evidence rather than argument: run the same 200 stratified captions through the hosted model and local Hy-MT3 (a few cents and about ten minutes), apply the mechanical checks, read the disagreements, and keep whichever is good enough. If the local output reads fine, use it and skip the API entirely.
- Not recommended: NLLB (worst on this text type, non-commercial licence), opus-mt-zh-en (2020 model, no slang handling), `llama-cpp-python` on this Windows machine (source build), live translation at request time (breaks the offline requirement).

### Gaps
- The recommendation rests on adjacent evidence (other language pairs, other platforms); the 200-caption pilot is what would confirm it for Kuaishou captions.
- Whether API credit with any provider is available is unknown; that determines the provider and whether the $5 minimum matters.
- Hy-MT3 under Ollama on this laptop is untested (downloads were out of scope), so the fallback's speed and prompt behaviour are estimates.
- Whether the translated file should be committed, published as a release asset, or regenerated by each reviewer is a project decision this research does not settle.
