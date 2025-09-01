from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import requests
import asyncio
from typing import Dict, Any, List, Optional
import logging
from pydantic import BaseModel

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Tink Proxy API",
    description="Proxy server for RideGuru and UpHail pricing APIs",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
RIDEGURU_API_URL = "https://ride.guru/api/fares.json"
UPHAIL_API_URL = "https://api.uphail.com/api/v2/rates"
REQUEST_TIMEOUT = 10

class CompareRequest(BaseModel):
    """Request model for compare endpoint"""
    start: Dict[str, float]  # For RideGuru: {"lat": 40.7128, "lng": -74.0060}
    end: Dict[str, float]    # For RideGuru: {"lat": 40.7589, "lng": -73.9851}
    orig: str               # For UpHail: "34.0533447265625,-118.24234771728516"
    dest: str               # For UpHail: "34.07308578491211,-118.39997100830078"
    cityName: Optional[str] = "Los Angeles"
    stateAbbr: Optional[str] = "CA"
    countryCode: Optional[str] = "US"
    verify: Optional[bool] = True

@app.get("/")
async def health_check():
    """Health check endpoint"""
    return {"ok": True, "message": "Tink Proxy API running 🚀"}

@app.post("/rideguru")
async def proxy_rideguru(request_body: Dict[Any, Any]):
    """
    Proxy endpoint for RideGuru API
    Forwards JSON payload to https://ride.guru/api/fares.json
    with browser-like headers to avoid 403.
    """
    try:
        logger.info(f"Proxying request to RideGuru API with body: {request_body}")

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/119.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json",
            "Referer": "https://ride.guru/estimate/"
        }

        response = requests.post(
            RIDEGURU_API_URL,
            json=request_body,
            timeout=REQUEST_TIMEOUT,
            headers=headers
        )

        response.raise_for_status()
        return response.json()

    except requests.exceptions.Timeout:
        logger.error("RideGuru API timeout")
        raise HTTPException(
            status_code=502,
            detail={
                "error": "Upstream API failed",
                "details": "RideGuru API request timed out"
            }
        )
    except requests.exceptions.RequestException as e:
        logger.error(f"RideGuru API error: {str(e)}")
        raise HTTPException(
            status_code=502,
            detail={
                "error": "Upstream API failed",
                "details": f"RideGuru API error: {str(e)}"
            }
        )
    except Exception as e:
        logger.error(f"Unexpected error in RideGuru proxy: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Internal server error",
                "details": str(e)
            }
        ) 

@app.get("/uphail")
async def proxy_uphail(
    orig: str = Query(..., description="Origin coordinates (lat,lng)"),
    dest: str = Query(..., description="Destination coordinates (lat,lng)"),
    verify: bool = Query(True, description="Verify parameter"),
    cityName: str = Query("Los Angeles", description="City name"),
    stateAbbr: str = Query("CA", description="State abbreviation"),
    countryCode: str = Query("US", description="Country code")
):
    """
    Proxy endpoint for UpHail API
    Forwards query parameters to https://api.uphail.com/api/v2/rates
    """
    try:
        # Build query parameters
        params = {
            "orig": orig,
            "dest": dest,
            "verify": verify,
            "cityName": cityName,
            "stateAbbr": stateAbbr,
            "countryCode": countryCode
        }
        
        logger.info(f"Proxying request to UpHail API with params: {params}")
        
        response = requests.get(
            UPHAIL_API_URL,
            params=params,
            timeout=REQUEST_TIMEOUT,
            headers={
                "User-Agent": "Tink-Proxy-API/1.0"
            }
        )
        
        # Check if request was successful
        response.raise_for_status()
        
        # Return the JSON response from UpHail
        return response.json()
        
    except requests.exceptions.Timeout:
        logger.error("UpHail API timeout")
        raise HTTPException(
            status_code=502,
            detail={
                "error": "Upstream API failed",
                "details": "UpHail API request timed out"
            }
        )
    except requests.exceptions.RequestException as e:
        logger.error(f"UpHail API error: {str(e)}")
        raise HTTPException(
            status_code=502,
            detail={
                "error": "Upstream API failed",
                "details": f"UpHail API error: {str(e)}"
            }
        )
    except Exception as e:
        logger.error(f"Unexpected error in UpHail proxy: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Internal server error",
                "details": str(e)
            }
        )

def normalize_rideguru_response(response_data: Dict[Any, Any]) -> List[Dict[str, Any]]:
    """
    Normalize RideGuru API response to standard format
    """
    normalized = []
    
    try:
        # RideGuru response structure analysis
        if isinstance(response_data, dict):
            # Check for different possible structures
            fares = response_data.get('fares', response_data.get('estimates', []))
            
            # If fares is not a list, check if response_data itself contains fare info
            if not isinstance(fares, list):
                fares = [response_data] if response_data else []
            
            for fare in fares:
                # Extract provider name
                provider = (
                    fare.get('service_name') or 
                    fare.get('name') or 
                    fare.get('display_name') or 
                    fare.get('product_name') or 
                    'Unknown'
                )
                
                # Extract fare information
                fare_min = (
                    fare.get('min_fare') or 
                    fare.get('fare_min') or 
                    fare.get('low_estimate') or 
                    fare.get('minimum_fare') or 
                    0
                )
                
                fare_max = (
                    fare.get('max_fare') or 
                    fare.get('fare_max') or 
                    fare.get('high_estimate') or 
                    fare.get('maximum_fare') or 
                    0
                )
                
                # Extract ETA
                eta = (
                    fare.get('eta_minutes') or 
                    fare.get('eta') or 
                    fare.get('pickup_estimate') or 
                    fare.get('wait_time') or 
                    0
                )
                
                # Convert string prices to numbers if needed
                if isinstance(fare_min, str):
                    fare_min = float(fare_min.replace('$', '').replace(',', '')) if fare_min else 0
                if isinstance(fare_max, str):
                    fare_max = float(fare_max.replace('$', '').replace(',', '')) if fare_max else 0
                
                normalized_fare = {
                    "provider": str(provider),
                    "fare_min": float(fare_min) if fare_min else 0,
                    "fare_max": float(fare_max) if fare_max else 0,
                    "eta": int(eta) if eta else 0
                }
                normalized.append(normalized_fare)
            
    except Exception as e:
        logger.error(f"Error normalizing RideGuru response: {str(e)}")
        logger.error(f"Response data: {response_data}")
        
    return normalized

def normalize_uphail_response(response_data: Dict[Any, Any]) -> List[Dict[str, Any]]:
    """
    Normalize UpHail API response to standard format
    """
    normalized = []
    
    try:
        # UpHail response structure analysis
        if isinstance(response_data, dict):
            # Check for different possible structures
            rates = (
                response_data.get('rates') or 
                response_data.get('estimates') or 
                response_data.get('rides') or 
                response_data.get('services') or
                []
            )
            
            # If rates is not a list, check if response_data itself contains rate info
            if not isinstance(rates, list):
                if response_data.get('provider') or response_data.get('service'):
                    rates = [response_data]
                else:
                    rates = []
            
            for rate in rates:
                # Extract provider name
                provider = (
                    rate.get('provider') or 
                    rate.get('service') or 
                    rate.get('name') or 
                    rate.get('service_name') or 
                    rate.get('display_name') or
                    'Unknown'
                )
                
                # Extract fare information
                fare_min = (
                    rate.get('price_min') or 
                    rate.get('fare_min') or 
                    rate.get('min_price') or 
                    rate.get('low_estimate') or 
                    rate.get('minimum_fare') or
                    0
                )
                
                fare_max = (
                    rate.get('price_max') or 
                    rate.get('fare_max') or 
                    rate.get('max_price') or 
                    rate.get('high_estimate') or 
                    rate.get('maximum_fare') or
                    0
                )
                
                # Extract ETA
                eta = (
                    rate.get('eta') or 
                    rate.get('estimated_time') or 
                    rate.get('wait_time') or 
                    rate.get('pickup_time') or 
                    rate.get('eta_minutes') or
                    0
                )
                
                # Convert string prices to numbers if needed
                if isinstance(fare_min, str):
                    fare_min = float(fare_min.replace('$', '').replace(',', '')) if fare_min else 0
                if isinstance(fare_max, str):
                    fare_max = float(fare_max.replace('$', '').replace(',', '')) if fare_max else 0
                
                normalized_fare = {
                    "provider": str(provider),
                    "fare_min": float(fare_min) if fare_min else 0,
                    "fare_max": float(fare_max) if fare_max else 0,
                    "eta": int(eta) if eta else 0
                }
                normalized.append(normalized_fare)
                
    except Exception as e:
        logger.error(f"Error normalizing UpHail response: {str(e)}")
        logger.error(f"Response data: {response_data}")
        
    return normalized

async def call_rideguru_async(rideguru_payload: Dict[Any, Any]) -> Dict[Any, Any]:
    """Async wrapper for RideGuru API call"""
    try:
        response = requests.post(
            RIDEGURU_API_URL,
            json=rideguru_payload,
            timeout=REQUEST_TIMEOUT,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Tink-Proxy-API/1.0"
            }
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"RideGuru async call failed: {str(e)}")
        raise e

async def call_uphail_async(uphail_params: Dict[str, Any]) -> Dict[Any, Any]:
    """Async wrapper for UpHail API call"""
    try:
        response = requests.get(
            UPHAIL_API_URL,
            params=uphail_params,
            timeout=REQUEST_TIMEOUT,
            headers={
                "User-Agent": "Tink-Proxy-API/1.0"
            }
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"UpHail async call failed: {str(e)}")
        raise e

@app.post("/compare")
async def compare_apis(request_data: CompareRequest):
    """
    Compare endpoint that calls both RideGuru and UpHail APIs in parallel
    Returns normalized merged response
    """
    try:
        logger.info(f"Running comparison with data: {request_data}")
        
        # Prepare RideGuru payload
        rideguru_payload = {
            "from": request_data.start,
            "to": request_data.end
        }
        
        # Prepare UpHail parameters
        uphail_params = {
            "orig": request_data.orig,
            "dest": request_data.dest,
            "verify": request_data.verify,
            "cityName": request_data.cityName,
            "stateAbbr": request_data.stateAbbr,
            "countryCode": request_data.countryCode
        }
        
        # Call both APIs in parallel
        tasks = [
            ("rideguru", call_rideguru_async(rideguru_payload)),
            ("uphail", call_uphail_async(uphail_params))
        ]
        
        # Wait for all tasks to complete (or fail)
        results = {}
        for api_name, task in tasks:
            try:
                result = await asyncio.create_task(task)
                results[api_name] = result
            except Exception as e:
                logger.error(f"{api_name} API failed in comparison: {str(e)}")
                results[api_name] = None
        
        # Normalize and merge results
        normalized_results = []
        
        # Process RideGuru results
        if results.get("rideguru"):
            rideguru_normalized = normalize_rideguru_response(results["rideguru"])
            normalized_results.extend(rideguru_normalized)
        
        # Process UpHail results
        if results.get("uphail"):
            uphail_normalized = normalize_uphail_response(results["uphail"])
            normalized_results.extend(uphail_normalized)
        
        # If no results, return error
        if not normalized_results:
            raise HTTPException(
                status_code=502,
                detail={
                    "error": "All upstream APIs failed",
                    "details": "Both RideGuru and UpHail APIs are unavailable"
                }
            )
        
        return normalized_results
        
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error(f"Unexpected error in compare endpoint: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Internal server error",
                "details": str(e)
            }
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000) 