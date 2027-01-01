import unittest
from pricelist.printing import arrange, pdf, plan_pages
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
            pages=plan_pages(dict(g,_phase_pdf=True))
            self.assertEqual(len(pages[0][1]),1)
            self.assertEqual(pages[0][1][0][-1],'push')
        from pricelist.printing import price_pages
        with patch('pricelist.printing.price_pages',wraps=price_pages) as render:
            pdf(groups[::-1],phase=True)
            self.assertEqual([c.args[0]['brand'] for c in render.call_args_list],['Honda','Kawasaki'])

    def test_all_brands_default_to_auto(self):
        groups=upgrade(read_json('original.json'))['groups']
        with patch('pricelist.printing.arrange', wraps=arrange) as planner:
            pdf(groups,include_factorial=True)
            self.assertEqual(planner.call_count,2)
            for call in planner.call_args_list:
                blocks=call.args[0]
                self.assertTrue(all(start==0 for _,_,start in blocks))
                self.assertIn('Yamaha',[name for name,_,_ in blocks])
