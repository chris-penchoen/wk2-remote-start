"""Authenticate to your own Jeep US account and request factory remote start."""
import logging
import os

from py_uconnect import Client
from py_uconnect.brands import JEEP_US
from py_uconnect.command import COMMAND_ENGINE_ON
from py_uconnect.exceptions import CommandTimeoutError

from schedule import allowed, enabled, local_now


def required(name):
    value = os.getenv(name, '').strip()
    if not value:
        raise RuntimeError(f'Missing app setting: {name}')
    return value


async def run(*, verify=True, claimed_date=None):
    if not verify and (not enabled() or not allowed() or claimed_date != local_now().date()):
        return 'skipped'
    email = required('UCONNECT_EMAIL')
    password = required('UCONNECT_PASSWORD')
    pin = required('UCONNECT_PIN')
    vin = required('UCONNECT_VIN').upper()
    if len(vin) != 17:
        raise RuntimeError('UCONNECT_VIN must be the intended 17-character VIN')
    async with Client(email, password, pin=pin, brand=JEEP_US) as client:
        vehicles = await client.refresh()
        jeep = vehicles.get(vin)
        if jeep is None:
            raise RuntimeError('Configured VIN not found in account')
        if not jeep.supports(COMMAND_ENGINE_ON):
            raise RuntimeError('Remote engine start is not advertised for configured vehicle')
        if verify:
            return 'verified'
        if jeep.ignition_on is True or jeep.fuel_low is True:
            return 'skipped_vehicle_status'
        # Authentication may take time. Check the window again before the command.
        if not enabled() or not allowed() or claimed_date != local_now().date():
            return 'skipped'
        try:
            ok = await client.command_verify(jeep.vin, COMMAND_ENGINE_ON, timeout=90)
        except CommandTimeoutError:
            logging.warning('Remote start completion unknown; do not retry automatically.')
            return 'unconfirmed'
        if not ok:
            return 'reported_failure'
        return 'reported_success'
