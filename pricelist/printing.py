"""Landscape long-bond PDF output using standard Python only."""
from .engine import price,terms,date
from pathlib import Path
import json,zlib
from decimal import Decimal, ROUND_HALF_UP
LOGOS = ('muti','hondasoc')

base=Path(__file__).resolve().parent
widths=json.loads((base/'metrics.json').read_text())
FACTORIAL=json.loads((base/'factorial.json').read_text())
logo_sizes=json.loads((base/'logo_sizes.json').read_text())
W,H=936,612
M=18  # Quarter-inch print margins at 72 points per inch.
TABLE=W-2*M
BOTTOM=H-M-15
INK=".02 .065 .115"
DP_INK=".015 .21 .38"
ROW_HEIGHTS=(29.5,29,28.5,28,27.5,27,26.5,26,25.5,25.2)
navy='0.045 0.13 0.24'
blue='0.02 0.32 0.55'
gray='0.16 0.25 0.36'
gold='1 .78 .22'
white='1 1 1'
stripe='.94 .96 .985'
rule='.76 .82 .89'

def encode(s):
    return str(s).replace('₱','PHP ').encode('cp1252','replace')

def width(s,size,b):
    return sum(widths[b][c] for c in encode(s))*size/1000

def wrap(s,w,size,b=0):
    lines=[]
    for line in str(s).splitlines():
        part=''
        for word in line.split():
            if width((part+' '+word).strip(),size,b)>w and part:
                lines.append(part)
                part=''
            for c in (' ' if part else '')+word:
                if width(part+c,size,b)>w:
                    lines.append(part)
                    part=''
                part+=c
        if part:lines.append(part)
    return lines

def factor_text(x,decimals=9):
    return format(Decimal(str(x)).quantize(Decimal(1).scaleb(-decimals),rounding=ROUND_HALF_UP),'f')

def factorial_info(groups,decimals=9,effective=None):
    rows=[{'label':FACTORIAL['label'],'rates':[factor_text(x,decimals) for x in FACTORIAL['rates']]}]
    for g in groups:
        if [Decimal(str(x)) for x in g['rates']]!=[Decimal(str(x)) for x in FACTORIAL['rates']]:
            rows.append({'label':g['brand']+' (custom)','rates':[factor_text(x,decimals) for x in g['rates']]})
    return dict(date=effective or (FACTORIAL['dates'][groups[0].get('region','Mindanao')] if groups else FACTORIAL['date']),rows=rows,notes=FACTORIAL['notes'])

class Page:
    def __init__(self):self.ops=[]
    def rect(self,x,y,w,h,color):
        self.ops.append(f'{color} rg {x} {H-y-h} {w} {h} re f')
    def chip(self,x,y,w,h,color):
        # Rounded badge drawn with cubic curves in PDF coordinates.
        y=H-y-h
        r=h/2
        a=x+r
        b=x+w-r
        k=1.33333*r
        self.ops.append(f'{color} rg {a} {y} m {b} {y} l {b+k} {y} {b+k} {y+h} {b} {y+h} c {a} {y+h} l {a-k} {y+h} {a-k} {y} {a} {y} c f')
    def txt(self,x,y,s,size=9,b=0,color=navy,w=TABLE,align='left'):
        if s is None:return
        s=f'{s:,}' if isinstance(s,int) else f'{s:,.2f}' if isinstance(s,float) else str(s)
        size=min(size,size*w/max(.01,width(s,size,b)))
        x+=(w-width(s,size,b))*dict(left=0,right=1,center=.5)[align]
        self.ops.append(f'{color} rg BT /F{b} {size:.3f} Tf {x:.2f} {H-y} Td <{encode(s).hex()}> Tj ET')
    def image(self,name,x,y,w,h):
        iw,ih=logo_sizes[name]
        scale=min(w/iw,h/ih);dw=iw*scale;dh=ih*scale
        self.ops.append(f'q {dw:.3f} 0 0 {dh:.3f} {x+(w-dw)/2:.3f} {H-y-(h+dh)/2:.3f} cm /{name} Do Q')
    def logos(self,layout):
        for name,x,y in layout['images']:
            self.image(name,x,y,48,39)
    def footer(self,n,total):
        # Leave the page number clear of the table and logo area.
        self.txt(M,H-M-3,f'Page {n} of {total}',8.5,1,gray,TABLE,'center')

# Dedicated Model/Code, Remarks and Promo Period columns.
COLS=[152,68,65,45,58,58,54,54,52]+[42]*7
assert sum(COLS)==TABLE
X=[M+sum(COLS[:i]) for i in range(len(COLS)+1)]

POSITIONS=('top-left','top-right','bottom-left','bottom-right','hidden')
def layout_for(g,num,notes):
    settings=g.get('logos',{})
    pair=settings.get(str(num),{})
    slots={k:[] for k in POSITIONS}
    for name in LOGOS:
        pos=pair.get(name,'default')
        if pos=='default':pos=settings.get('default',{}).get(name,'top-right')
        slots[pos].append(name)
    images=[]
    for pos,names in slots.items():
        if pos=='hidden':continue
        x=M if pos.endswith('left') else W-M-51*len(names)+3
        y=M if pos.startswith('top') else H-M-39
        images.extend((name,x+51*i,y) for i,name in enumerate(names))
    left=51*len(slots['top-left'])
    right=51*len(slots['top-right'])
    bottom=bool(slots['bottom-left'] or slots['bottom-right'])
    lines=wrap(notes,TABLE-left-right-190,8.2)
    if len(lines)>12:raise ValueError('Shorten the print notes to 12 lines')
    return dict(date_x=W-M-right-166,images=images,lines=lines,x=M+left,bottom=bottom,
                start=M+33+max(39,len(lines)*9.8),
                end=H-M-44 if bottom else BOTTOM)

# Printable label, tint and text color for each independent tag.
TAGS={
    'changed':('PRICE CHANGE','1 .93 .66','.48 .23 0'),
    'new':('NEW MODEL','.82 .96 .88','0 .32 .18'),
    'push':('PUSH MODEL','.85 .92 1',blue),
    'phase':('PHASE OUT MODEL','1 .90 .84','.58 .18 .04')
}

def highlight(row,values):
    choice=row.get('highlight','auto')
    flags=set(choice if isinstance(choice,list) else [choice])
    if choice=='push':flags.add('auto')
    if 'auto' in flags:
        if row.get('baseline') is None:flags.add('new')
        elif row['baseline']!=[row['inputs'][0],*values]:flags.add('changed')
    if row.get('phase_out'):flags.add('phase')
    return '+'.join(tag for tag in TAGS if tag in flags) or 'none'

def phase_list(groups):
    # A single pagination pass, retaining each source list's own payment factors.
    rows=[]
    for g in sorted(groups,key=lambda g:(g['brand'].removesuffix(' Push Model').casefold(),g['region'],g['brand'])):
        brand=g['brand'].removesuffix(' Push Model')
        for r in g['rows']:
            if r.get('phase_out') and not r.get('inactive') and not r.get('omit'):
                rows.append(dict(r,_brand=brand,_region=g['region'],_date=g['date'],_rates=g['rates']))
    return dict(_phase_pdf=True,brand='Brand',notes='',rows=rows,page_limit=0,
                logos={'default':{'muti':'top-right','hondasoc':'hidden'}})

def date_block(page,layout,iso,region):
    x=layout['date_x']
    page.rect(x,M,166,39,'.925 .952 .985')
    page.rect(x,M,3,39,gold)
    page.txt(x+10,M+13,region.upper()+'   /   EFFECTIVE DATE',8,1,blue,149)
    page.txt(x+10,M+31,date.fromisoformat(iso).strftime('%d %B %Y'),13,1,navy,149)

def plan_pages(g,scale=1.0,combine=False,row_height=ROW_HEIGHTS[0],prepared=None):
    pages=[];chunk=[];alternate=False
    phase=g.get('_phase_pdf',False)
    both='\n'.join(dict.fromkeys((g['notes']+'\n'+g.get('extra','')).splitlines()))
    def begin():
        return layout_for(g,len(pages)+1,both if combine else g.get('extra',g['notes']) if alternate else g['notes'])
    def finish():
        if chunk:pages.append((layout,chunk[:]))
    for row in g['rows']:
        if row.get('section') and not combine and g.get('extra'):
            finish();chunk=[];alternate=True
        if row.get('omit') or row.get('inactive') or row.get('phase_out',False)!=phase:continue
        if not chunk:
            layout=begin();y=layout['start']
        if prepared is not None and id(row) in prepared:
            model_lines,remarks,promos,values,height,mark=prepared[id(row)]
        else:
            model_size=9 if width(row['model'],9.6*scale,1)>COLS[0]-9 else 9.6
            model_lines=[(s,1,navy,model_size) for s in wrap(row['model'],COLS[0]-9,model_size*scale,1)]
            code_size=8 if len(row['code'])>44 else 8.5
            model_lines.extend((s,0,gray,code_size) for s in wrap(row['code'],COLS[0]-9,code_size*scale))
            if phase:
                stamp=row['_region']+'  /  '+date.fromisoformat(row['_date']).strftime('%d %b %Y')
                model_lines.insert(0,(row['_brand'].upper(),1,blue,9))
                model_lines.append((stamp,0,gray,8))
            values=price(row,row['_rates'] if phase else g['rates'])
            mark=highlight(row,values)
            remarks=wrap(row['remarks'],COLS[1]-9,8.5*scale)
            if mark!='none':remarks[:0]=[TAGS[k][0] for k in mark.split('+')]
            promos=wrap(row.get('promo',''),COLS[2]-9,8.5*scale)
            height=4+10*max(len(model_lines),len(remarks),len(promos))
            if prepared is not None:
                prepared[id(row)]=(model_lines,remarks,promos,values,height,mark)
        height=max(row_height,height)*scale
        if y+height>layout['end'] and chunk:
            finish();chunk=[];layout=begin();y=layout['start']
        if height>layout['end']-layout['start']:raise ValueError('Shorten model, remarks or promo period text')
        chunk.append((model_lines,remarks,promos,values,height,mark))
        y+=height
    finish()
    return pages

def print_plan(g):
    # Choose the roomiest rows that keep the minimum page count. Cache only
    # for this layout pass, since edited prices and factors can change wrapping.
    prepared={}
    compact=plan_pages(g,row_height=ROW_HEIGHTS[-1],prepared=prepared)
    pages=compact
    for height in ROW_HEIGHTS[:-1]:
        candidate=plan_pages(g,row_height=height,prepared=prepared)
        if len(candidate)<=len(compact):
            pages=candidate
            break
    limit=g.get('page_limit',0)
    if not limit or len(pages)<=limit:return pages,1.0
    # First try natural-size packing without forced source-page breaks.
    pages=plan_pages(g,combine=True,row_height=ROW_HEIGHTS[-1],prepared=prepared)
    if len(pages)<=limit:return pages,1.0
    lo,hi=.05,1.0
    if len(plan_pages(g,lo,True,ROW_HEIGHTS[-1]))>limit:raise ValueError('Increase the page limit to fit all models')
    for _ in range(18):
        mid=(lo+hi)/2
        if len(plan_pages(g,mid,True,ROW_HEIGHTS[-1]))<=limit:lo=mid
        else:hi=mid
    return plan_pages(g,lo,True,ROW_HEIGHTS[-1]),lo

def print_stats(g):
    pages,scale=print_plan(g)
    return {'pages':len(pages),'size_percent':round(scale*100),'small':scale<.8}

def price_pages(g):
    pages,scale=print_plan(g)
    result=[]
    for layout,chunk in pages:
        p=Page()
        p.logos(layout)
        p.bottom_logos=layout['bottom']
        if g.get('_phase_pdf'):
            p.txt(M,M+16,'Phase Out Models',18,1,navy)
            p.txt(M,M+33,'MOTORCYCLE PRICE LIST    /    PHP      •      Region and effective date appear under each model. See the applicable brand list for terms.',9,0,blue,TABLE-60)
        else:
            date_block(p,layout,g['date'],g['region'])
        for j,line in enumerate(layout['lines']):
            title=line.upper().startswith(('PRICE LIST FOR','REBATE '))
            p.txt(layout['x'],M+7+j*9.8,line,8.2,int(title),blue if title else navy,layout['date_x']-layout['x']-8)
        y=layout['start']
        def cell(j,baseline,val,b=0,col=navy,size=9,align='right'):
            p.txt(X[j]+3,baseline,val,size,b,col,COLS[j]-6,align)
        p.rect(M,y-28,TABLE,2,gold)
        p.rect(M,y-26,TABLE,26,navy)
        p.rect(X[8],y-26,COLS[8],26,DP_INK)
        p.rect(X[9],y-26,W-M-X[9],26,blue)
        cell(0,y-15,g['brand'].upper(),1,gold,10.6,'left')
        cell(0,y-4,'Model / Code',1,white,8,'left')
        for j,title in enumerate(['Model / Code','Remarks','Promo Period','LP','Debit Card','Credit Card','COD','LCP','DP']):
            if j==0:continue
            cell(j,y-9,title,1,white,10.5 if j in (6,7,8) else 9.5,'left' if j<3 else 'center')
        p.txt(X[9],y-16,'MONTHLY INSTALLMENTS (MONTHS)',8.6,1,white,W-M-X[9],'center')
        for j,t in enumerate(terms,9):cell(j,y-4,str(t),1,white,9.8,'center')
        for n,(lines,remarks,promos,v,h,mark) in enumerate(chunk):
            tags=mark.split('+') if mark!='none' else []
            if tags:
                p.rect(M,y,TABLE,h,stripe if n%2 else white)
                for k,tag in enumerate(tags):
                    p.rect(M,y+k*h/len(tags),2,h/len(tags),TAGS[tag][2])
            elif n%2:p.rect(M,y,TABLE,h,stripe)
            p.rect(X[8],y,COLS[8],h,stripe if n%2 else white)
            for x in X[1:-1]:p.rect(x,y,.45,h,rule)
            mid=y+h/2
            def body_cell(j,offset,val,b=0,col=navy,size=9,align='right'):
                cell(j,mid+offset*scale,val,b,col,size*scale,align)
            for j,(line,b,c,size) in enumerate(lines):
                body_cell(0,3+(j-(len(lines)-1)/2)*10,line,b,c,size,'left')
            for col,arr in ((1,remarks),(2,promos)):
                for j,line in enumerate(arr):
                    offset=3+(j-(len(arr)-1)/2)*10
                    if col==1 and j<len(tags):
                        _,tint,ink=TAGS[tags[j]]
                        p.chip(X[1]+2,mid+(offset-7.7)*scale,COLS[1]-4,9.4*scale,ink)
                        p.txt(X[1]+5,mid+(offset-.4)*scale,line,7*scale,1,white,COLS[1]-10,'center')
                    else:
                        body_cell(col,offset,line,0,blue if col==1 else gray,8.5,'left')
            # Align all four price columns on one baseline. Keep the internal LP code separate.
            body_cell(3,3.6,v[1],1,blue,9.5,'center')
            for j,value in enumerate(v[2:6],4):
                body_cell(j,3.8,value,1,INK,12 if j in (6,7) else 11.5)
            if v[5] is None:
                p.txt(X[8],mid+3*scale,'No installment offer',9*scale,1,gray,W-M-X[8],'center')
            else:
                p.rect(X[8],mid,W-M-X[8],.4*scale,rule)
                # Two aligned payment lines with sufficient clearance for bold numerals.
                pitch=min(14.75,h/(2*scale))
                dp_size=min(12.5,pitch-.95)
                for start,center in ((6,-pitch/2),(14,pitch/2)):
                    body_cell(8,center+dp_size*.34,v[start],1,DP_INK,dp_size)
                    for column,amount in enumerate(v[start+1:start+8],9):
                        body_cell(column,center+3.65,amount,1,INK,10.7)
            y+=h
            if n+1<len(chunk):p.rect(M,y-.4*scale,TABLE,.4*scale,rule)
        result.append(p)
    return result

def factorial_page(groups,include_notes=False,decimals=9,region='Mindanao',logos=None,effective=None):
    info=factorial_info(groups,decimals,effective)
    p=Page()
    layout=layout_for({'logos':{'default':logos or {}}},1,'')
    p.logos(layout)
    p.bottom_logos=layout['bottom']
    date_block(p,layout,info['date'],region)
    p.txt(layout['x'],M+15,'FACTORIAL',15,1,navy)
    p.txt(layout['x'],M+31,'FACTORS BY TERM (MONTHS)',9,1,blue)
    columns=[TABLE-7*104]+[104]*7
    x=[M+sum(columns[:i]) for i in range(8)]
    y=M+52
    p.rect(M,y-3,TABLE,3,gold)
    p.rect(M,y,TABLE,28,navy)
    for j,title in enumerate(['Brand']+list(map(str,terms))):
        p.txt(x[j]+7,y+18,title,10,1,white,columns[j]-14,'left' if j==0 else 'center')
    y+=28
    for i,row in enumerate(info['rows']):
        if i%2==0:p.rect(M,y,TABLE,30,stripe)
        for j,val in enumerate([row['label']]+row['rates']):
            p.txt(x[j]+7,y+19,val,11.5,1,INK,columns[j]-14,'left' if j==0 else 'center')
        y+=30
        p.rect(M,y-.5,TABLE,.5,rule)
    if include_notes:
        y+=27
        p.txt(M,y,'TERMS AND CONDITIONS',10,1,blue)
        y+=15
        for note in info['notes']:
            for line in wrap(note,TABLE-8,9):
                y+=12
                if y>BOTTOM:raise ValueError('Too many customized factor rows to print the notes on one page. Export without notes.')
                p.txt(M+3,y,line,9)
    return p

def arrange(blocks):
    """Keep each list contiguous. Backtrack when an automatic list would leave a gap."""
    blocks=[b for b in blocks if b[1]]
    total=sum(len(items) for _,items,_ in blocks)
    slots=[None]*total
    automatic=[]
    last=False
    for name,items,start in blocks:
        if start==0:
            automatic.append(items)
            continue
        if start==-1:
            if last:raise ValueError('Choose only one last list per region.')
            last=True
            start=total-len(items)+1
        i=start-1
        if i<0 or i+len(items)>total or any(x is not None for x in slots[i:i+len(items)]):
            raise ValueError(f'{name} needs {len(items)} page(s) starting at {start}. Check for overlaps or choose Auto in Arrange pages.')
        slots[i:i+len(items)]=items
    def fill(remaining):
        if not remaining:return True
        i=slots.index(None)
        tried=set()
        for j,items in enumerate(remaining):
            n=len(items)
            if n in tried:continue
            tried.add(n)
            if i+n>total or any(x is not None for x in slots[i:i+n]):continue
            slots[i:i+n]=items
            if fill(remaining[:j]+remaining[j+1:]):return True
            slots[i:i+n]=[None]*n
        return False
    if not fill(automatic):raise ValueError('The remaining lists cannot fit together. Set more lists to Auto in Arrange pages.')
    return slots

def pdf(groups,include_factorial=False,factorial_only=False,factorial_notes=False,decimals=9,region=None,region_settings=None,phase=False):
    pages=[]
    if phase:
        pages=price_pages(phase_list(groups))
        if not pages:raise ValueError('No printable phase-out models. Tag active models and clear Exclude from PDF.')
    elif include_factorial or factorial_only:
        regions=[region] if region else list(dict.fromkeys(g.get('region','Mindanao') for g in groups))
        for reg in regions:
            opt=(region_settings or {}).get(reg,{})
            local=[g for g in groups if g.get('region','Mindanao')==reg]
            factor=factorial_page(local,opt.get('factorial_notes',factorial_notes),opt.get('decimals',decimals),reg,opt.get('logos'),opt.get('factor_date'))
            blocks=[] if factorial_only else [(g['brand'],price_pages(g),g.get('print_start',0)) for g in local]
            pages.extend(arrange(blocks+[('Factorial',[factor],0)]))
    else:
        for g in groups:pages.extend(price_pages(g))
    if not pages:raise ValueError('No printable models selected')
    streams=[]
    for n,p in enumerate(pages,1):
        p.footer(n,len(pages))
        streams.append(zlib.compress('\n'.join(p.ops).encode()))
    kids=' '.join(f'{7+2*i} 0 R' for i in range(len(streams)))
    objs=[b'<< /Type /Catalog /Pages 2 0 R >>',f'<< /Type /Pages /Count {len(streams)} /Kids [{kids}] >>'.encode()]
    for f in ('Helvetica','Helvetica-Bold'):
        objs.append(f'<< /Type /Font /Subtype /Type1 /BaseFont /{f} /Encoding /WinAnsiEncoding >>'.encode())
    for name in LOGOS:
        image=(base/(name+'.jpg')).read_bytes()
        iw,ih=logo_sizes[name]
        objs.append(f'<< /Type /XObject /Subtype /Image /Width {iw} /Height {ih} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(image)} >>\nstream\n'.encode()+image+b'\nendstream')
    for stream in streams:
        objs.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W} {H}] /Resources << /Font << /F0 3 0 R /F1 4 0 R >> /XObject << /muti 5 0 R /hondasoc 6 0 R >> >> /Contents {len(objs)+2} 0 R >>'.encode())
        objs.append(f'<< /Length {len(stream)} /Filter /FlateDecode >>\nstream\n'.encode()+stream+b'\nendstream')
    out=bytearray(b'%PDF-1.4\n')
    offsets=''
    for i,o in enumerate(objs,1):
        offsets+=f'{len(out):010} 00000 n \n'
        out.extend(f'{i} 0 obj\n'.encode()+o+b'\nendobj\n')
    count=len(objs)+1
    out.extend(f'xref\n0 {count}\n0000000000 65535 f \n{offsets}trailer\n<< /Size {count}\n/Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF'.encode())
    return bytes(out)
