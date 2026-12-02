# Amazon Location route estimates

The public lots service calls Amazon Location Routes v2 using its normal AWS credential chain. No AWS key is sent to the browser. Set `AWS_REGION` to a supported region; the verified development account uses `us-east-1`.

The runtime identity needs `geo-routes:CalculateRoutes` on `arn:aws:geo-routes:us-east-1::provider/default`. Give this permission to the deployed service role or instance profile. Terminal credentials alone do not grant the deployed service access.

The endpoint `POST /v1/navigation/driving-eta` requires an authenticated user. It sends the selected departure time and `UseTrafficData` and returns a duration and arrival time in UTC. Each click on Calculate Arrival requests a fresh browser location and then calls this endpoint through FastAPI. The user may override the arrival time manually. When location permission is denied or the provider is unavailable, the field stays editable.

Calls are billable under Amazon Location Routes Core. Production should also use an AWS budget alert and service quota; the current process-local navigation limit of 10 requests per minute per client IP is not a distributed spending cap.

The current origin control uses browser geolocation. Manual origin entry and address autocomplete require separate implementation.
