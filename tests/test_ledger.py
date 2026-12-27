import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from llm_cost_ledger.cli import DataError,estimate,load_rates,parse_record,records,summarize,money

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.rates={"m":(Decimal(2),Decimal(8),Decimal("0.50"))}
        self.row={"date":"2026-12-01","project":"demo","model":"m","input_tokens":1000000,"output_tokens":200000,"cached_input_tokens":400000}
    def test_cost(self):self.assertEqual(estimate(parse_record(self.row),self.rates),Decimal("3.0"))
    def test_unknown(self):self.assertIsNone(estimate(parse_record(dict(self.row,model="other")),self.rates))
    def test_cache_bounds(self):
        with self.assertRaises(DataError):parse_record(dict(self.row,cached_input_tokens=1000001))
    def test_negative_and_boolean(self):
        for v in (-1,False,1.2):
            with self.assertRaises(DataError):parse_record(dict(self.row,input_tokens=v))
    def test_date(self):
        with self.assertRaises(DataError):parse_record(dict(self.row,date="2026-02-30"))
    def test_group_and_unpriced(self):
        result=summarize([parse_record(self.row),parse_record(dict(self.row,model="x"))],self.rates,"project")
        self.assertEqual(result["total"]["known_cost_usd"],"3.000000")
        self.assertEqual(result["total"]["unpriced_records"],1)
        self.assertEqual(result["unpriced_models"],["x"])
    def test_date_filter(self):self.assertEqual(summarize([parse_record(self.row)],self.rates,start="2026-12-02")["total"]["records"],0)
    def test_rounding(self):self.assertEqual(money(Decimal("0.0000005")),"0.000001")
    def test_rates_load(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"r.json";p.write_text(json.dumps({"m":{"input":2,"output":4}}))
            self.assertEqual(load_rates(p)["m"],(Decimal(2),Decimal(4),Decimal(2)))
    def test_line_error(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"r.jsonl";p.write_text("{}\n")
            with self.assertRaisesRegex(DataError,"line 1"):list(records(p))
