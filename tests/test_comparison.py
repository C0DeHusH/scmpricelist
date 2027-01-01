from unittest import TestCase
from pricelist.comparison import compare
from pricelist.service import upgrade,read_json,response

class Regional(TestCase):
    def setUp(self):
        self.groups=[dict(brand='Honda',region=reg,date='2027-03-01',rows=[dict(model='Test',code='A')])
                     for reg in ('Mindanao','Luzon')]
        self.values=[[[100,'XX',200,330.25,410,None]],[[99,'YY',204,330.61,410,500]]]
    def test_pricing(self):
        result=compare(self.groups,self.values)[0]
        self.assertEqual(result['delta'],[-1,4,.36,0,None])
        self.assertEqual(result['status'],'Different')
        self.groups[0]['rows'][0]['inactive']=True
        self.assertEqual(compare(self.groups,self.values)[0]['status'],'Luzon only')
    def test_matching(self):
        self.groups[0]['rows'][0]['code']='B'
        r=compare(self.groups,self.values)[0]
        self.assertEqual(r['status'],'Review')
        self.assertEqual(r['delta'],[None]*5)
        for g in self.groups:g['rows'][0]['code']=''
        self.assertEqual(compare(self.groups,self.values)[0]['method'],'Name')
        self.groups[0]['rows']*=2
        self.values[0]*=2
        self.assertTrue(all(x['status']=='Review' for x in compare(self.groups,self.values)))
    def test_factor_dates(self):
        s=upgrade(read_json('original.json'))
        s['settings']['Luzon']['factor_date']='2027-01-25'
        data=response(s,0)
        self.assertEqual(data['factorial']['Luzon']['date'],'2027-01-25')
        self.assertEqual(data['factorial']['Mindanao']['date'],'2027-01-02')
        self.assertEqual(sum(bool(row['l'])+bool(row['m']) for row in data['comparison']),247)
        s['settings']['Luzon']['factor_date']='2027-02-31'
        with self.assertRaises(ValueError):response(s,0)
