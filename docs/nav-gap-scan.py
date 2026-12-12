#!/usr/bin/env python3
"""NAV-gap scanner: Coinbase tokenized stocks NAV vs DEX market price.
Public APIs only, read-only. Research only, not financial advice."""
import json, urllib.request, datetime
UA={'User-Agent':'nav-gap-board/1.0'}
def get(url):
    return json.load(urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=30))
tokens=get('https://api.coinbase.com/v1/tokenized-stocks')['tokens']
watch=['GOOGLc','TSLAc','MSTRc','CRCLc','INTCc','SNDKc','ANTc','AMDc','ARMc','ORCLc','NFLXc','PYPLc','QCOMc','DELLc','SMCIc','IONQc','RBLXc','ADBEc','SNOWc','DDOGc']
by={t['symbol']:t for t in tokens}
rows=[]
for sym in watch:
    t=by.get(sym)
    if not t: continue
    addr=t['contract_address']
    try:
        pairs=get(f'https://api.dexscreener.com/latest/dex/tokens/{addr}').get('pairs') or []
    except Exception as e:
        pairs=[]
    pairs=[p for p in pairs if p.get('chainId')=='base' and p.get('priceUsd')]
    pairs.sort(key=lambda p:(p.get('liquidity') or {}).get('usd') or 0,reverse=True)
    best=pairs[0] if pairs else None
    nav=t.get('nav_price'); mkt=float(best['priceUsd']) if best else None
    gap=((mkt-nav)/nav*100) if (nav and mkt) else None
    rows.append({'symbol':sym,'name':t['name'],'contract':addr,'multiplier':t.get('multiplier'),
      'nav':nav,'nav_updated':t.get('nav_price_updated_at'),'market':mkt,
      'gap_pct':round(gap,3) if gap is not None else None,
      'dex':best.get('dexId') if best else None,
      'liquidity_usd':(best.get('liquidity') or {}).get('usd') if best else None,
      'volume24h_usd':(best.get('volume') or {}).get('h24') if best else None,
      'pair_url':best.get('url') if best else None})
snap={'generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'sources':['https://api.coinbase.com/v1/tokenized-stocks','https://api.dexscreener.com/latest/dex/tokens/<contract>'],
 'disclaimer':'Research only, not financial advice. NAV feeds freeze off-hours/weekends; gaps may be thin, stale, or unexecutable after fees/slippage.',
 'app_header':'x-hivemindos-app: app_7d7e5aafd321','rows':rows}
open('/tmp/nav-snapshot.json','w').write(json.dumps(snap,indent=2))
for r in rows: print(r['symbol'],'NAV',r['nav'],'MKT',r['market'],'GAP%',r['gap_pct'],'LIQ',r['liquidity_usd'])
