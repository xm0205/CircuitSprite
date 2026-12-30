import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
from circuit_sprite.parser import parse_esch2, parse_v3_log
from circuit_sprite.trace import trace_net

ROOT=Path(__file__).resolve().parents[1]
SAMPLE=ROOT/"examples/minimal_probe/sch/Schematic2/P1.esch2"
START=(100,100)
END=(300,200)
DROP="6fb88a9c73b374b4"


class TraceTests(unittest.TestCase):
    def test_normal_actual_eda_sample(self):
        r=trace_net(parse_esch2(SAMPLE),"NET_PROBE",START,END)
        self.assertTrue(r["reachable"])
        self.assertEqual([s["segment_id"] for s in r["path"]],["f252009dec3231e6",DROP])
        self.assertEqual(r["segment_count"],2)

    def test_open_does_not_modify_source(self):
        before=hashlib.sha256(SAMPLE.read_bytes()).digest()
        r=trace_net(parse_esch2(SAMPLE),"NET_PROBE",START,END,DROP)
        self.assertFalse(r["reachable"])
        self.assertEqual(r["path"],[])
        self.assertEqual(r["active_segment_count"],1)
        self.assertEqual(r["reachable_vertices"],[[100,100],[300,100]])
        self.assertEqual(hashlib.sha256(SAMPLE.read_bytes()).digest(),before)

    def test_invalid_input(self):
        s=parse_esch2(SAMPLE)
        with self.assertRaisesRegex(ValueError,"No drawable"):
            trace_net(s,"NOT_A_NET",START,END)
        with self.assertRaisesRegex(ValueError,"exact existing"):
            trace_net(s,"NET_PROBE",(1,1),END)
        with self.assertRaisesRegex(ValueError,"Unknown"):
            trace_net(s,"NET_PROBE",START,END,"not-a-segment")

    def test_cli(self):
        base=[sys.executable,"-B","-m","circuit_sprite","trace",str(SAMPLE),"--net","NET_PROBE","--start","100","100","--end","300","200"]
        r=subprocess.run(base,capture_output=True,text=True,encoding="utf-8",check=True)
        self.assertTrue(json.loads(r.stdout)["reachable"])
        bad=subprocess.run(base+["--drop-segment","unknown"],capture_output=True,text=True,encoding="utf-8")
        self.assertEqual(bad.returncode,2)

    def test_log_updates_and_deletions(self):
        def line(t,i,ticket,data):
            return json.dumps({"type":t,"id":i,"ticket":ticket})+"||"+(json.dumps(data) if data is not None else "")+"|"
        log=[line("DOCHEAD","a",0,{"docType":"SCH_PAGE","uuid":"a"}),
             line("LINE","same",1,{"startX":10}),line("LINE","same",3,{"startX":30}),
             line("LINE","same",2,{"startX":20}),
             line("DOCHEAD","b",0,{"docType":"SCH_PAGE","uuid":"b"}),
             line("LINE","same",1,{"startX":5}),line("LINE","deleted",1,{"startX":4}),
             line("LINE","deleted",2,None)]
        self.assertEqual({(r["doc_uuid"],r["id"]):r["data"]["startX"] for r in parse_v3_log("\n".join(log))},
                         {("a","same"):30,("b","same"):5})


if __name__=="__main__":
    unittest.main()
