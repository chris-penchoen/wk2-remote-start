# Jeep scheduled remote start (Azure Functions)

Automatically request the factory remote start on your own Jeep through the Uconnect / SiriusXM Guardian cloud service on weekday mornings. No additional vehicle hardware or always-on computer. Python 3.12, Azure Functions Flex Consumption, and the unofficial [py-uconnect](https://github.com/hass-uconnect/py-uconnect) library.

The original cloud command was physically tested on a 2018 Grand Cherokee WK2 with active Guardian service. This generalized release has not been live-tested. Other vehicles, regions and account types are not confirmed compatible; the US Jeep brand configuration is used. The official Jeep app must already be able to remotely start your vehicle. This does not replace a subscription or bypass factory safety interlocks.

**Safety:** only enable unattended remote start when the vehicle is parked outdoors in a safe, well-ventilated location. Never use it in a garage or other enclosed space. Disable the schedule before parking inside, servicing the vehicle, or lending it out. Confirm local idling rules. An unexpected alarm activation occurred on the original vehicle; an aftermarket SGW bypass was suspected but not confirmed. Test in person before enabling unattended use; disable immediately if any abnormal behavior occurs. API confirmation is not physical confirmation of ignition.

## 1. Get the project

Clone the repository using its GitHub **Code** button, or download and extract its ZIP. Open the resulting folder. You need an Azure subscription and [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) plus [Azure Functions Core Tools v4](https://learn.microsoft.com/azure/azure-functions/functions-run-local). Azure may charge for execution, storage and monitoring; configure a budget and review pricing before deploying.

```sh
git clone https://github.com/chris-penchoen/wk2-remote-start.git
cd wk2-remote-start
```

## 2. Create your own Azure resources

In [Azure Portal](https://portal.azure.com), create a Function App with these settings:

- Hosting plan: Flex Consumption; runtime: Python 3.12; operating system: Linux.
- Choose your own unique app name, resource group, supported region and storage account. Keep public access to the storage container disabled.
- Use the default storage connection-string configuration for `AzureWebJobsStorage`. This version needs that connection string for its atomic daily claim; managed-identity-only storage is not implemented.
- Keep always-ready instances at zero unless you intentionally want additional charges. Application Insights is useful for seeing results.

In the new Function App, open **Settings > Environment variables > App settings** (or Configuration in older portal layouts). Add the following values, save and apply. Do not modify Azure's other generated settings.

| Setting | Value |
| --- | --- |
| `JEEP_ENABLED` | `false` (leave disabled until verification) |
| `JEEP_TIMEZONE` | Your IANA timezone, e.g. `America/Los_Angeles` |
| `JEEP_START_TIME` | Your local weekday time, e.g. `08:00` (24-hour) |
| `UCONNECT_EMAIL` | Your own Jeep account email |
| `UCONNECT_PASSWORD` | Your own Jeep account password |
| `UCONNECT_PIN` | Your remote command security PIN |
| `UCONNECT_VIN` | Your own 17-character VIN; required to select exactly one vehicle |

Enter credentials only in Azure app settings (or use Key Vault references). Never commit them to Git, paste them into issue reports, or share the function key. Limit access to the Function App and storage account. Do not enable verbose HTTP logging.

## 3. Deploy

From the repository root in a terminal:

```sh
az login
az account set --subscription YOUR_SUBSCRIPTION_NAME_OR_ID
cd azure
func azure functionapp publish YOUR_FUNCTION_APP_NAME
```

Replace the uppercase placeholders with your own values. Core Tools performs the Python remote build. Deploy only to your newly created app, not to an existing app containing unrelated functions. [Microsoft deployment documentation](https://learn.microsoft.com/azure/azure-functions/python-build-options).

## 4. Verify without starting the vehicle

Keep `JEEP_ENABLED=false`. In Azure Portal, open your Function App > Functions > verify > Get Function URL. Copy the function URL privately; it includes a secret key. Use **Test/Run** in the portal with POST and the function key, or send a POST to the copied URL using an HTTP client you control. Never share that URL.

A successful response is `{"verified":true,"vehicle_command_sent":false}`. This means the account authenticated, the configured VIN was found, and the API advertises engine start. It does not guarantee physical operation. If verification fails, confirm the credentials, VIN and subscription; check Application Insights for sanitized error types. Do not enable the schedule until verification works.

## 5. Supervised first start and normal use

Park outdoors, ensure it is safe to start, and be physically present. On a weekday, set `JEEP_START_TIME` to a few minutes ahead in your local timezone, save `JEEP_ENABLED=true`, and observe the vehicle and logs. Once done, set `JEEP_ENABLED=false`. If the test succeeds, set your normal weekday start time and enable again only when safe. The daily claim means you will not receive another scheduled attempt on the same local date for the same VIN in this storage account. Do not delete claims to force a retry. Use the official Jeep app for manual commands when safe.

To pause: set `JEEP_ENABLED=false`, save, and stop the app if immediate shutdown is needed. A command already sent cannot be recalled by disabling the app. To resume: enable only after checking where the vehicle is parked.

## How it works

The timer runs once per minute, but does not contact Jeep outside the five-minute weekday window. IANA timezone rules account for daylight saving time; missed spring-forward local times are skipped, and repeated local times still share one date claim. The timer skips past-due invocations. The private blob container records an atomic claim per hashed VIN and local date before contacting Uconnect. Do not run multiple copies with separate storage accounts for the same vehicle. A claim remains after failure or uncertainty, deliberately preventing automatic command retries. After authentication the code rechecks the time window, enable switch and claimed date. The API's ignition and low-fuel flags are checked; factory safety checks remain authoritative. No automatic HVAC commands are sent; factory comfort settings apply.

The read-only, function-key-protected verification endpoint cannot send vehicle commands. There is no remote-start HTTP endpoint. `reported_success` means API success, `unconfirmed` means completion unknown, and `reported_failure` means the API reported failure. None should be treated as direct observation of the vehicle. Azure and the Jeep service are best effort; exact ignition time is not guaranteed. The unofficial API can change at any time.

## Tests

Run `python -m unittest discover -s tests -v` from the repository root. These tests use no credentials or network access. They check the scheduling logic and disabled default. The generalized release has not been deployed to Azure or tested against a live vehicle.

## Cost and cleanup

The one-minute timer produces about 43,000 invocations per 30-day month, even when disabled by the app setting. No Jeep API calls occur outside the window. Storage, compute and log ingestion can incur charges; Azure free grants vary by subscription and are not a guarantee of zero cost. Stop the app or delete the dedicated resource group when no longer needed (only if it contains no other resources).

## Optional school-day and weather restrictions

The default remains weekdays at the configured time. Add these optional Azure app settings to restrict starts further; do not commit personal settings.

| Setting | Value |
| --- | --- |
| `JEEP_SCHOOL_MODE` | `weekdays` (default) or `custom` |
| `JEEP_SCHOOL_DATES_JSON` | For custom mode, a JSON array of actual school dates, e.g. `["2026-11-30","2026-12-01"]`; dates not listed are skipped |
| `JEEP_EXTRA_NO_SCHOOL_DATES` | Comma-separated ISO dates to exclude in any mode |
| `JEEP_LIVE_CLOSURES` | `true` to enable the public school status page check; defaults to false |
| `JEEP_CLOSURE_URL` | Official public HTTPS school status page; required when live closures are enabled |
| `JEEP_CLOSURE_PAGE_IDENTITY` | Text that identifies your school's status page; required |
| `JEEP_CLOSURE_START_MARKER`, `JEEP_CLOSURE_END_MARKER` | Optional pair of text markers bracketing current announcements (excluding future calendar events) |
| `JEEP_WEATHER_ENABLED` | `true` to enable temperature restrictions; defaults to false |
| `JEEP_WEATHER_LAT`, `JEEP_WEATHER_LON` | Your own approximate city coordinates; required when weather gating is enabled |
| `JEEP_COLD_F`, `JEEP_HOT_F` | Defaults to 50 and 70. Starts only strictly below the cold threshold or above the hot threshold |

For custom mode, enter actual attendance dates for your school, including early release days if desired. Keep dates updated and use the extra exclusions setting for changes. No school district or personal location is bundled.

The live status page check is best-effort and opt-in. It detects common closure and delay wording in server-rendered HTML. Choose a dedicated current-status page or configure the two markers to isolate current announcements. Verify the identity and markers against your own page, and test both normal and closure notices before enabling unattended operation. Invalid or unavailable pages prevent starts. Private notifications, JavaScript-only alerts and unfamiliar wording may be missed; ambiguous announcements can cause a conservative skip. No universal school closure API is provided. Do not put credentials or personal configuration in source control.

Weather uses [Open-Meteo](https://open-meteo.com/en/docs) current model estimates at the time of execution (15-minute resolution), not an on-vehicle sensor. No API key is required for personal use. Invalid, unavailable or stale weather data prevents a start. Both exact threshold temperatures are skipped. These gates run before the durable daily claim and never send vehicle commands themselves.

The new offline tests cover the calendar, weather thresholds and freshness, and closure parser fixtures. They do not verify live vehicle or Azure operation. When updating an existing deployment, disable automatic starts, deploy, verify read-only, and supervise the next scheduled start before resuming.
