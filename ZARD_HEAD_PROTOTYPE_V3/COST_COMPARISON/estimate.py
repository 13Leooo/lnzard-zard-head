"""Illustrative quote sensitivities, with delivery and tax included."""
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
d=json.loads((ROOT/'VALIDATION_REPORT/mesh-audit.json').read_text())
# These are budget test coefficients, not observed supplier prices.
scenarios={
    'low':(15,300,4000,5000,.10),
    'middle':(23,550,7000,7500,.10),
    'high':(35,800,11000,11000,.10),
}
with (ROOT/'COST_COMPARISON/scenarios.csv').open('w',newline='') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(('scheme','scenario','volume_cm3','print_piece_count','rate_JPY_cm3','setup_JPY_piece',
                'finishing_JPY','shipping_JPY','tax_assumption','delivered_JPY',
                'JPY_cm3_to_hit_80000_given_other_assumptions','JPY_cm3_to_hit_100000_given_other_assumptions'))
    for k,v in d['schemes'].items():
        for label,(rate,setup,finish,ship,tax) in scenarios.items():
            n=v['count']
            cm3=v['volume_cm3']
            fixed=setup*n+finish+ship
            total=(rate*cm3+fixed)*(1+tax)
            limit=lambda target: (target/(1+tax)-fixed)/cm3
            w.writerow((k,label,round(cm3,2),n,rate,setup,finish,ship,tax,round(total),round(limit(80000),2),
                        round(limit(100000),2)))
