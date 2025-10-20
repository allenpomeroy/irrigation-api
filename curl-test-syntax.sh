#!/bin/bash
API_TOKEN="1234567890abcdef"
RELAY="plants"
ACTION="off"
PI_HOST="https://gctl1.pomeroy.us:5000"
curl -k -H "Authorization: Bearer $API_TOKEN" -H "Content-Type: application/json" -d '{"relay": "'$RELAY'", "action": "'$ACTION'"}' $PI_HOST/irrigation

# should see this output
#{"action":"off","output":"plants relay turned off","relay":"plants","success":true}
