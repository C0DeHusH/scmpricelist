import unittest
from pricelist.printing import arrange, pdf, plan_pages, phase_list, highlight
from pricelist.catalog import upgrade, read_json
from unittest.mock import patch

class PrintOptions(unittest.TestCase):
    def test_order(self):
        self.assertEqual(arrange([('Yamaha',[4,5],-1),('A',[1,2],0),('B',[3],3)]),[1,2,3,4,5])
        with self.assertRaises(ValueError):
            arrange([('A',[1,2],1),('B',[3],2)])
        with self.assertRaises(ValueError):
            arrange([('A',[1],-1),('B',[2],-1)])

    def test_phase(self):
        groups=upgrade(read_json('original.json'))['groups'][:2]
        for g in groups:
            g['rows']=g['rows'][:3]
            for row in g['rows']:row.update(phase_out=True,highlight='push')
            g['rows'][1]['inactive']=True
            g['rows'][2]['omit']=True
            self.assertFalse(plan_pages(g))
        from pricelist.engine import price
        merged=phase_list(groups[::-1])
        self.assertEqual([r['_brand'] for r in merged['rows']],['Honda','Kawasaki'])
        pages=plan_pages(merged)
        self.assertEqual(len(pages),1)
        self.assertEqual(len(pages[0][1]),2)
        for g,entry in zip(groups,pages[0][1]):
            self.assertEqual(entry[-1],'push+phase')
            self.assertEqual(entry[3],price(g['rows'][0],g['rates']))
        self.assertTrue(pdf(groups,phase=True).startswith(b'%PDF'))

    def test_multi_tags(self):
        from pricelist.engine import price
        from pricelist.service import validate_row
        g=upgrade(read_json('original.json'))['groups'][0]
        r=g['rows'][0]
        r.update(highlight=['auto','push'],phase_out=True)
        r['inputs'][0]+=100
        v=price(r,g['rates'])
        validate_row(r)
        self.assertEqual(highlight(r,v),'changed+push+phase')
        r['highlight']=['auto','changed','new','push']
        self.assertEqual(highlight(r,v),'changed+new+push+phase')
        r['highlight']=[]
        self.assertEqual(highlight(r,v),'phase')
        r['highlight']=['invalid']
        with self.assertRaises(ValueError):validate_row(r)

    def test_all_brands_default_to_auto(self):
        groups=upgrade(read_json('original.json'))['groups']
        with patch('pricelist.printing.arrange', wraps=arrange) as planner:
            pdf(groups,include_factorial=True)
            self.assertEqual(planner.call_count,2)
            for call in planner.call_args_list:
                blocks=call.args[0]
                self.assertTrue(all(start==0 for _,_,start in blocks))
                self.assertIn('Yamaha',[name for name,_,_ in blocks])
