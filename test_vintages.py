import unittest
from decimal import Decimal as D
from vintages import anchors, observations, paths, read_csv, LATE


class VintageTest(unittest.TestCase):
    def setUp(self):
        self.dates = ["2024-01-31", "2024-02-29"]
        self.series = {
            self.dates[0]: {"2023-09-01": D("3.6"), "2023-12-01": D("3.7")},
            LATE: {"2023-09-01": D("3.6"), "2023-12-01": D("3.5"), "2024-01-01": D("9")},
            "DEXUSEU": {"2024-01-31": D("2.1"), "2024-02-02": D("1"), "2024-03-01": D("1.1")}}

    def test_revision_holds_observation_months_fixed(self):
        row, = paths(observations(self.series,self.dates), 0)
        self.assertEqual((row["observed"],row["entry"]),("2023-12-01","2024-02-02"))
        self.assertEqual((row["original_nav"], row["revised_nav"]), (1.025,1.075))
        self.series[LATE]["2023-12-01"] = D("3.7")
        same, = paths(observations(self.series,self.dates))
        self.assertEqual(same["original_nav"],same["revised_nav"])

    def test_future_data_and_gaps(self):
        with self.assertRaises(ValueError):
            anchors("2023-11-30",self.series[self.dates[0]])
        with self.assertRaises(ValueError):
            anchors("2024-02-01",{"2023-12-01": D("3")})
        self.series["DEXUSEU"].pop("2024-02-02")
        with self.assertRaises(ValueError):
            list(observations(self.series,self.dates))

    def test_input_integrity(self):
        header = b"observation_date,DEXUSEU\n"
        row = b"2024-02-02,1.1\n"
        with self.assertRaises(ValueError):
            read_csv(header+row+row, "DEXUSEU")
        with self.assertRaises(ValueError):
            read_csv(header+row, "UNRATE")
        self.assertEqual(len(read_csv(header+row+b"2024-02-03,.\n", "DEXUSEU")),1)
