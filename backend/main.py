from fastapi import FastAPI, Request, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os, json, re, requests, csv, io, math
from dotenv import load_dotenv

load_dotenv()

HF_API_TOKEN = os.getenv('HF_API_TOKEN')
HF_MODEL = os.getenv('HF_MODEL', 'mistralai/Mistral-7B-Instruct-v0.2')
FRONTEND_ORIGIN = os.getenv('FRONTEND_ORIGIN', 'http://localhost:3000')

app = FastAPI(title='Loan Filter Agent - Free (Mistral optional)')
app.add_middleware(CORSMiddleware, allow_origins=[FRONTEND_ORIGIN, '*'], allow_methods=['*'], allow_headers=['*'])

# Simple in-memory store (for demo). You can swap to Postgres later.
LOANS = [
    {'id':1,'bank':'HDFC Bank','product':'Home Loan Classic','amount_min':500000,'amount_max':5000000,'rate_min':7.25,'rate_max':9.5,'tenure_min':5,'tenure_max':30,'customer_type':'salaried','purpose':'home','notes':'No prepayment charges'},
    {'id':2,'bank':'SBI','product':'Personal Flexi','amount_min':10000,'amount_max':200000,'rate_min':10.5,'rate_max':18.0,'tenure_min':1,'tenure_max':5,'customer_type':'salaried','purpose':'personal','notes':'Flexible EMI'},
    {'id':3,'bank':'Axis Bank','product':'Car Loan Plus','amount_min':50000,'amount_max':2000000,'rate_min':8.5,'rate_max':11.5,'tenure_min':1,'tenure_max':7,'customer_type':'salaried','purpose':'auto','notes':'Balance transfer available'},
    {'id':4,'bank':'Small Finance Bank','product':'Micro Business Loan','amount_min':10000,'amount_max':500000,'rate_min':12.0,'rate_max':20.0,'tenure_min':1,'tenure_max':3,'customer_type':'self-employed','purpose':'business','notes':'Designed for MSME'},
]

class ChatIn(BaseModel):
    message: str
    session_id: str = None

def call_hf_inference(prompt: str):
    """Call Hugging Face Inference API if token available. Returns text or raises."""
    if not HF_API_TOKEN:
        raise RuntimeError('HF_API_TOKEN not set')
    url = f'https://api-inference.huggingface.co/models/{HF_MODEL}'
    headers = {'Authorization': f'Bearer {HF_API_TOKEN}', 'Accept': 'application/json'}
    payload = { 'inputs': prompt, 'parameters': {'max_new_tokens': 256, 'do_sample': False} }
    r = requests.post(url, headers=headers, json=payload, timeout=30)
    r.raise_for_status()
    try:
        out = r.json()
        # HF returns different shapes; attempt to extract text
        if isinstance(out, dict) and 'error' in out:
            raise RuntimeError(out['error'])
        if isinstance(out, list):
            # e.g., [{'generated_text': '...'}]
            if 'generated_text' in out[0]:
                return out[0]['generated_text']
            else:
                return str(out[0])
        return str(out)
    except Exception as e:
        raise

def simple_rule_parse(query: str):
    q = query.lower()
    filters = {}
    m = re.search(r'(\d+[\d,\.]*)\s*(lakh|lac)', q)
    if m:
        num = float(m.group(1).replace(',',''))
        filters['amount'] = int(num*100000)
    else:
        m2 = re.search(r'₹\s*([\d,]+)', query)
        if m2:
            filters['amount'] = int(m2.group(1).replace(',',''))
    m = re.search(r'(\d+)\s*(years|year|yrs|yr)', q)
    if m:
        filters['max_tenure'] = int(m.group(1))
    m = re.search(r'under\s*(\d+(?:\.\d+)?)\s*%', q)
    if m:
        filters['max_rate'] = float(m.group(1))
    for p in ['home','personal','auto','education','business']:
        if p in q:
            filters['purpose'] = p
            break
    for c in ['salaried','self-employed','student','retired']:
        if c in q:
            filters['customer_type'] = c
            break
    filters['_raw_query'] = query
    return filters

def calc_emi(P, annual_rate_percent, years):
    if P is None or annual_rate_percent is None or years is None or years==0:
        return None
    r = annual_rate_percent/100.0/12.0
    n = int(years*12)
    if r == 0:
        return P/n
    emi = P * r * (1 + r)**n / ((1 + r)**n - 1)
    return emi

@app.post('/chat')
async def chat(payload: ChatIn):
    msg = payload.message
    # Preferred: call Hugging Face if token set
    if HF_API_TOKEN:
        try:
            # Create a prompt that asks model to both answer and extract filters as JSON when asked
            prompt = f"""You are a helpful assistant for loan search. When user asks general questions, answer conversationally.
If user asks to filter loans, extract a JSON object with keys: amount (number), max_tenure (years), max_rate (percent), purpose, customer_type.
User: {msg}
"""
            text = call_hf_inference(prompt)
            # Return model text directly
            return {'response': text}
        except Exception as e:
            # Fall back to rule parser if HF failed
            pass

    # Rule-based fallback
    filters = simple_rule_parse(msg)
    results = LOANS
    if 'amount' in filters:
        a = filters['amount']
        results = [r for r in results if r['amount_min'] <= a <= r['amount_max']]
    if 'max_rate' in filters:
        mr = filters['max_rate']
        results = [r for r in results if (r.get('rate_min') is not None and r['rate_min'] <= mr) or (r.get('rate_max') is not None and r['rate_max'] <= mr)]
    if 'purpose' in filters:
        results = [r for r in results if filters['purpose'] in r.get('purpose','').lower()]

    if not results:
        reply = "I couldn't find matching loans. Try relaxing filters or upload more loan data."
        return {'response': reply}
    # Build reply with EMI examples and simple ranking by rate_min
    def score(r):
        return (r.get('rate_min') or 1e6)
    results.sort(key=score)
    lines = [f"Found {len(results)} matching loan(s):"]
    for r in results:
        amt = filters.get('amount') or max(r['amount_min'], min(r['amount_max'], 100000))
        tenure = filters.get('max_tenure') or r['tenure_max']
        rate = (r.get('rate_min') if r.get('rate_min') is not None else r.get('rate_max'))
        emi = calc_emi(amt, rate, tenure if tenure>0 else 1)
        emi_str = f"EMI approx ₹{emi:,.0f}/month" if emi else "EMI N/A"
        lines.append(f"- {r['bank']} | {r['product']} | rate {r.get('rate_min','-')}-{r.get('rate_max','-')}% | tenure {r.get('tenure_min')}-{r.get('tenure_max')} yrs | {emi_str}")
    return {'response': '\n'.join(lines)}

@app.post('/upload_csv')
async def upload_csv(file: UploadFile = File(...)):
    content = await file.read()
    s = content.decode('utf-8')
    reader = csv.DictReader(io.StringIO(s))
    count = 0
    for row in reader:
        def conv(x, cast, default=None):
            try:
                return cast(x) if x not in (None, '') else default
            except:
                return default
        item = {
            'id': len(LOANS)+1,
            'bank': row.get('bank','').strip(),
            'product': row.get('product','').strip(),
            'amount_min': conv(row.get('amount_min'), float, 0),
            'amount_max': conv(row.get('amount_max'), float, 1e12),
            'rate_min': conv(row.get('rate_min'), float, None),
            'rate_max': conv(row.get('rate_max'), float, None),
            'tenure_min': conv(row.get('tenure_min'), int, 0),
            'tenure_max': conv(row.get('tenure_max'), int, 100),
            'customer_type': row.get('customer_type','').strip(),
            'purpose': row.get('purpose','').strip(),
            'notes': row.get('notes','').strip(),
        }
        LOANS.append(item)
        count += 1
    return {'imported': count}

@app.get('/health')
async def health():
    return {'status':'ok'}
