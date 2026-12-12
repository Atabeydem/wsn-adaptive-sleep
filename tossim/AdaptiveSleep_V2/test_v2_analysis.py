from __future__ import print_function
import os
import tempfile
import unittest
from run_v2 import inspect, compare_traffic, CORE, TOLERANCE, HEADERS

class AnalyzerTests(unittest.TestCase):
    def setUp(self):
        fd,self.path=tempfile.mkstemp()
        os.close(fd)
    def tearDown(self):
        os.unlink(self.path)
    def log(self, extra=''):
        with open(self.path,'w') as f:
            for n in range(21):
                f.write('0:0:0.100000000 DEBUG (%d): V2_CONFIG: node=%d policy=3 traffic=0 fixed=2048 batch=3 arrival=1\n'%(n,n))
            f.write('0:0:2.000000000 DEBUG (1): ENQUEUE: node=1 seq=0 queue=1 radio=0\n')
            f.write('0:0:2.000000000 DEBUG (1): WAKE_ADVANCE: node=1 old_remaining=1000 new_delay=832 age=0\n')
            f.write('0:0:2.500000000 DEBUG (0): RX: sink=0 source=1 seq=0\n')
            f.write('0:0:4.000000000 DEBUG (1): OVERFLOW: node=1 seq=1 queue=4\n')
            f.write('0:0:14.500000000 DEBUG (1): ENQUEUE: node=1 seq=2 queue=1 radio=0\n')
            f.write('0:0:5.000000000 DEBUG (1): SERVICE_CONTINUE: node=1 completed=1 queued=2\n')
            f.write(extra)
    def test_accounting(self):
        self.log()
        gen, delivered, eligible, ontime, missed, dmr, advances, continuations=inspect(self.path,0,CORE[3],15000000000)
        self.assertEqual((len(gen),delivered,eligible,ontime,missed,dmr,advances,continuations),(3,1,2,1,1,50.0,1,1))
        self.assertEqual(len(HEADERS),33)
    def test_wrong_config(self):
        self.log()
        self.assertRaises(RuntimeError,inspect,self.path,0,CORE[2],15000000000)
    def test_wake_cannot_move_later(self):
        self.log('0:0:5.000000000 DEBUG (1): WAKE_ADVANCE: node=1 old_remaining=100 new_delay=101 age=0\n')
        self.assertRaises(RuntimeError,inspect,self.path,0,CORE[3],15000000000)
    def test_batch_limit(self):
        self.log('0:0:5.000000000 DEBUG (1): SERVICE_CONTINUE: node=1 completed=3 queued=2\n')
        self.assertRaises(RuntimeError,inspect,self.path,0,CORE[3],15000000000)
    def test_traffic(self):
        self.assertEqual(compare_traffic({(1,0):0},{(1,0):TOLERANCE}),TOLERANCE)
        self.assertRaises(RuntimeError,compare_traffic,{(1,0):0},{(1,0):TOLERANCE+1})
        self.assertRaises(RuntimeError,compare_traffic,{(1,0):0},{(2,0):0})

if __name__=='__main__': unittest.main()
