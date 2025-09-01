# 📖 Tink Proxy API Documentation

Your backend acts as a **proxy layer** for RideGuru and UpHail.  
Base URL depends on environment:  

- **Local** → `http://127.0.0.1:8000`  
- **Vercel** → `https://your-app-name.vercel.app`  

---

## 🔹 Health Check
**Endpoint**:  
```
GET /
```

**Response**:  
```json
{ "ok": true, "message": "Tink Proxy API running 🚀" }
```

---

## 🔹 RideGuru Proxy
**Endpoint**:  
```
POST /rideguru
```

**Description**:  
Forwards a JSON payload to RideGuru’s fare API.  

**Request Body (example)**:
```json
{
  "start": "32.713623,-117.16016",
  "end": "33.135177,-117.174591",
  "distance": 58488.656,
  "duration": 2486.275,
  "start_a": "San Diego, California, United States",
  "end_a": "San Marcos, California, United States",
  "start_place_id": "place.291711212",
  "end_place_id": "place.292743404"
}
```

**Response (example)**:
```json
{
  "provider": "UberX",
  "fare_min": 25,
  "fare_max": 32,
  "eta": 4
}
```

---

## 🔹 UpHail Proxy
**Endpoint**:  
```
GET /uphail
```

**Description**:  
Fetches fare estimates from UpHail using query parameters.  

**Query Parameters (required)**:
- `orig` → origin coordinates (lat,long)  
- `dest` → destination coordinates (lat,long)  
- `verify` → true/false  
- `cityName` → City name (e.g., Los Angeles)  
- `stateAbbr` → State abbreviation (e.g., CA)  
- `countryCode` → Country code (e.g., US)  

**Example Request**:
```
GET /uphail?orig=34.0533447265625,-118.24234771728516&dest=34.07308578491211,-118.39997100830078&verify=true&cityName=Los+Angeles&stateAbbr=CA&countryCode=US
```

**Response (example)**:
```json
{
  "provider": "Lyft",
  "fare_min": 27,
  "fare_max": 35,
  "eta": 5
}
```

---

## 🔹 Compare (RideGuru + UpHail)
**Endpoint**:  
```
POST /compare
```

**Description**:  
Calls both RideGuru and UpHail and returns a **normalized list** of results.  

**Request Body (example)**:
```json
{
  "rideguru": {
    "start": "32.713623,-117.16016",
    "end": "33.135177,-117.174591",
    "distance": 58488.656,
    "duration": 2486.275,
    "start_a": "San Diego, California, United States",
    "end_a": "San Marcos, California, United States",
    "start_place_id": "place.291711212",
    "end_place_id": "place.292743404"
  },
  "uphail": {
    "orig": "34.0533447265625,-118.24234771728516",
    "dest": "34.07308578491211,-118.39997100830078",
    "verify": true,
    "cityName": "Los Angeles",
    "stateAbbr": "CA",
    "countryCode": "US"
  }
}
```

**Response (example)**:
```json
[
  { "provider": "UberX", "fare_min": 25, "fare_max": 32, "eta": 4 },
  { "provider": "Lyft", "fare_min": 27, "fare_max": 35, "eta": 5 }
]
```

---

⚡ Pro tips:
- Test easily via Swagger UI:  
  `http://127.0.0.1:8000/docs` (local) or  
  `https://your-app.vercel.app/docs` (Vercel).  
- Add your **frontend** on top of this API without dealing with external scraping.  
