import ast,operator,decimal
from decimal import Decimal as D
from datetime import date
terms=[6,9,12,18,24,30,36]
keys=['LP','DEBIT','CREDIT','COD','LCP','DP','DP2']
ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}

def formula(source,env):
    def calc(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):
            return D(str(n.value))
        if isinstance(n,ast.Name) and n.id in env:return env[n.id]
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
            return -calc(n.operand) if isinstance(n.op,ast.USub) else calc(n.operand)
        if isinstance(n,ast.BinOp) and type(n.op) in ops:
            return ops[type(n.op)](calc(n.left),calc(n.right))
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and not n.keywords:
            fn=n.func.id
            args=[calc(x) for x in n.args]
            if fn in ('SUM','MIN','MAX') and args:return dict(SUM=sum,MIN=min,MAX=max)[fn](args)
            if fn in ('ROUND','ROUNDUP','ROUNDDOWN') and len(args) in (1,2):
                digits=args[1] if len(args)==2 else 0
                if digits in range(-6,7):
                    return args[0].quantize(D(1).scaleb(-int(digits)),dict(ROUNDUP=decimal.ROUND_UP,ROUNDDOWN=decimal.ROUND_DOWN,ROUND=decimal.ROUND_HALF_UP)[fn])
        raise ValueError('Check names and operators. Use only earlier fields.')
    if len(source)>180:raise ValueError('Formula too long')
    return calc(ast.parse(source.strip().lstrip('=').upper(),mode='eval').body)

def price(row,rates):
    if not row['model'].strip():raise ValueError('Enter a model description')
    env=dict(zip(['SRP','SUPPORT','C','D','E'],map(lambda x:D(str(x)),row['inputs'])))
    if not 0<env['SRP']<10**9:raise ValueError('Enter a positive SRP')
    for key,s in zip(keys,row['f']):
        if row['cash'] and key=='LCP':break
        try:
            n=formula(s,env)
            if not 0<=n<10**9:raise ValueError('Use a nonnegative amount below 1 billion.')
            if key in ('DEBIT','CREDIT') and n==n.quantize(D('.01')):
                env[key]=int(n) if n==n.to_integral_value() else n
            elif n==n.to_integral_value():env[key]=int(n)
            else:raise ValueError('Use whole pesos. Card prices may have two decimal places.')
        except Exception as ex:raise ValueError(key+' — '+str(ex))
    code=lp_code(env['LP'])
    result=[env['LP'],code]+[float(env[k]) if isinstance(env[k],D) else env[k] for k in keys[1:5] if k in env]
    if row['cash']:return result[:5]+[None]*17
    for key in keys[5:]:
        dp=env[key]
        if dp>env['LCP']:raise ValueError('DP exceeds LCP')
        result.append(dp)
        result.extend(int((D(env['LCP']-dp)*D(str(rate))).to_integral_value(rounding=decimal.ROUND_HALF_UP if key=='DP2' and row['nearest'] else decimal.ROUND_UP)) for rate in rates)
    return result


def lp_code(amount):
    # 1→A, 2→D, 3→M, 4→I, 5→T, 6→W, 7→R, 8→O, 9→N, 0→G.
    # Reproduce the source workbook's C separator and its final GG omission.
    n=str(amount)
    if len(n) in (5,6):n=n[:-3]+'C'+n[-3:]
    encoded=n.translate(str.maketrans('1234567890','ADMITWRONG'))
    return encoded[:-2] if encoded.endswith('GG') else encoded
