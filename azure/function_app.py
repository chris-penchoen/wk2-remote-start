"""Azure Functions scheduler with durable one-attempt-per-date protection."""
import hashlib
import logging
import os

import azure.functions as func
from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import BlobServiceClient

from schedule import allowed, enabled, local_now
from start_jeep import run, required
from gates import gate

app = func.FunctionApp()


def claim(date):
    # Storage holds a VIN hash, not the VIN or account credentials.
    vehicle_key = hashlib.sha256(required('UCONNECT_VIN').upper().encode()).hexdigest()
    blob = f'{vehicle_key}/{date.isoformat()}.json'
    with BlobServiceClient.from_connection_string(os.environ['AzureWebJobsStorage']) as service:
        container = service.get_container_client('jeep-start-claims')
        try:
            container.create_container()
        except ResourceExistsError:
            pass
        try:
            container.upload_blob(blob, b'{"attempted":true}', overwrite=False)
        except ResourceExistsError:
            return False
    return True


@app.timer_trigger(schedule='0 * * * * *', arg_name='timer',
                   run_on_startup=False, use_monitor=True)
async def morning_start(timer: func.TimerRequest):
    try:
        if not enabled() or timer.past_due or not allowed():
            return
        date = local_now().date()
        decision = gate(local_now())
        if decision != 'eligible':
            logging.info('Scheduled start skipped: %s', decision)
            return
        if not enabled() or not allowed() or date != local_now().date():
            return
        if not claim(date):
            return
        result = await run(verify=False, claimed_date=date)
        logging.info('Scheduled start result: %s', result)
    except Exception as exc:
        # Never log API bodies or credentials. Keep the daily claim even on failure.
        logging.error('Scheduled start failed (%s); no automatic command retry.', type(exc).__name__)
        raise RuntimeError('Scheduled start failed') from None


@app.route(route='verify', methods=['POST'], auth_level=func.AuthLevel.FUNCTION)
async def verify(req: func.HttpRequest):
    try:
        await run(verify=True)
        return func.HttpResponse('{"verified":true,"vehicle_command_sent":false}', mimetype='application/json')
    except Exception as exc:
        logging.error('Verification failed (%s)', type(exc).__name__)
        return func.HttpResponse('{"verified":false,"vehicle_command_sent":false}', status_code=502, mimetype='application/json')
