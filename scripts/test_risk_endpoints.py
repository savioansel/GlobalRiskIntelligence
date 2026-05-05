from fastapi.testclient import TestClient
from backend.main import app
import json

client = TestClient(app)
tests = [
    ('/api/maritime/analyze', {'origin_port':'INBOM','destination_port':'NLRTM','vessel_type':'Container Ship','cargo_type':'Container','cargo_value_usd':50000000,'route_preference':'shortest'}),
    ('/api/aviation/analyze', {'origin_icao':'VABB','destination_icao':'EGLL','aircraft_type':'Boeing 777-300ER','cargo_type':'Passenger & Belly Cargo','insured_value_usd':150000000,'route_preference':'shortest'}),
    ('/api/railway/analyze', {'origin_station':'NDLS','destination_station':'CSMT','cargo_value_usd':2000000,'train_type':'Express Freight','route_preference':'shortest'}),
]

for path, body in tests:
    print('---', path)
    res = client.post(path, json=body, timeout=30)
    print(res.status_code)
    try:
        print(json.dumps(res.json(), indent=2))
    except Exception as e:
        print('JSON parse failed:', str(e), res.text)
