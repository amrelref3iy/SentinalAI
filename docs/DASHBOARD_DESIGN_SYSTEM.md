# X-IDS Dashboard Design System

The frontend uses the supplied Cinematic Academic direction: midnight navy surfaces, cyan interaction accents, high contrast typography, thin structural borders, and restrained network geometry. The interface remains a responsive application with natural scrolling.

## Tokens

Tokens live in `frontend/src/index.css`. Semantic roles include canvas `#030914`, background `#08111F`, panel `#0B1C2E`, raised panel `#102438`, accent `#4BDCF5`, benign `#7EF7E8`, malicious `#FF9D8F`, warning `#F0B45C`, and purple `#B48CFF`.

## Interaction

The sidebar changes pages and collapses on desktop. Projector Mode raises contrast while preserving content and behavior. Reduced motion is supported by `prefers-reduced-motion`. Dashboard metrics and charts remain empty until an API analysis succeeds. The hero network illustration is decorative, not live telemetry.

## Data conventions

The current API returns a single decoded `prediction` and fractional `confidence` per request. `confidence_percent` is preferred when returned; otherwise the frontend converts the fractional `confidence` to percent. Unknown predictions remain unknown and do not count as benign. Threat-rate denominators are guarded for empty results.
