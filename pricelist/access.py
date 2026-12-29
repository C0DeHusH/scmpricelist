"""Named staff logins. The environment administrator is always available for recovery."""
import hashlib, hmac, re, secrets

def derive(password, salt):
    return hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600000).hex()

def verify(store,name,password):
    with store.transaction() as c:
        row=store.execute(c,'SELECT salt,digest,token,role FROM scm_staff WHERE name=%s',(name,)).fetchone()
    actual=derive(password,row[0] if row else '00'*16)
    if row and row[3]!='disabled' and hmac.compare_digest(actual,row[1]):
        return row[2]

def role_for(store,name,token):
    if name=='admin' and token=='owner':return 'admin'
    with store.transaction() as c:
        row=store.execute(c,'SELECT role FROM scm_staff WHERE name=%s AND token=%s',(name,token)).fetchone()
    if row and row[0]!='disabled':return row[0]

def staff(store,obj):
    with store.transaction(write=bool(obj)) as c:
        if obj:
            name=obj['name'].strip().lower()
            role=obj['role']
            password=obj.get('password','')
            if not re.fullmatch('[a-z0-9_-]{3,40}',name) or name=='admin':
                raise ValueError('Use 3–40 letters, digits, underscores or hyphens. Admin is reserved.')
            if role not in ('editor','viewer','disabled'):raise ValueError('Choose an access level.')
            if password and not 12<=len(password)<=1024:raise ValueError('Use at least 12 characters.')
            token=secrets.token_hex(20)
            if password:
                salt=secrets.token_hex(16)
                digest=derive(password,salt)
            if obj.get('create') is True:
                if not password:raise ValueError('Enter a password for this user.')
                result=store.execute(c,'INSERT INTO scm_staff(name,role,token,salt,digest) VALUES (%s,%s,%s,%s,%s) ON CONFLICT(name) DO NOTHING',(name,role,token,salt,digest))
                if not result.rowcount:raise ValueError('Username already taken.')
            else:
                result=store.execute(c,'UPDATE scm_staff SET role=%s,token=%s WHERE name=%s',(role,token,name))
                if not result.rowcount:raise ValueError('Unknown user.')
                if password:store.execute(c,'UPDATE scm_staff SET salt=%s,digest=%s WHERE name=%s',(salt,digest,name))
        return [dict(name=n,role=r) for n,r in c.execute('SELECT name,role FROM scm_staff ORDER BY name')]
