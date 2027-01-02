"""Video details, and the rule for which IDs get a vector of their own."""

import unittest

import numpy as np

from recsys.data.video_inputs import read_video_inputs, shared_slots
from tests.helpers import temporary_folder, write_csv


class VideoInputsTest(unittest.TestCase):
    def test_reads_details_in_id_order_and_drops_unsure_labels(self) -> None:
        path = temporary_folder(self) / "catalog.csv"
        write_csv(path, ("video_id", "author_id", "upload_type", "video_duration"),
                  [(7, "30", "Web", "3000"), (2, "20", "", ""), (5, "30", "Web", "60000")])
        topics = {7: {"tag:1": 1.0, "category_1:a": 0.9}, 2: {}, 5: {"category_1:a": 0.9, "category_2:b": 0.2}}
        videos = read_video_inputs(path, topics)
        self.assertEqual(videos.creator.tolist(), [1, 2, 2])
        self.assertEqual(videos.labels.tolist(), [[0, 0], [1, 0], [2, 1]])
        self.assertEqual((videos.upload_type.tolist(), videos.upload_types), ([0, 1, 1], 2))
        self.assertEqual(videos.length.tolist(), [0, 12, 5])
        with self.assertRaisesRegex(ValueError, "different videos"):
            read_video_inputs(path, {7: {}})

    def test_rare_ids_share_slots_and_common_ones_do_not(self) -> None:
        counts = np.array([9, 0, 5, 4, 5] + [1] * 500)
        slot, slots = shared_slots(counts, 5, 16)
        self.assertEqual((slot[[0, 2, 4]].tolist(), slots), ([16, 17, 18], 19))
        rare = np.delete(slot, [0, 2, 4])
        self.assertEqual((rare.min(), rare.max(), len(set(rare))), (0, 15, 16))


if __name__ == "__main__":
    unittest.main()
