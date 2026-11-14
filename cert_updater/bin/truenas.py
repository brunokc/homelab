#!/usr/bin/env python3

import asyncio
import json
import logging
import websockets

LOGGER = logging.getLogger(__name__)

class TrueNasApi:
    def __init__(self, target, secure=True, **kwargs):
        scheme = "wss" if secure else "ws"
        self._url = f"{scheme}://{target}/api/current"
        self._kwargs = kwargs
        self._id = 0
        self._ws = None


    async def connect(self):
        if self._ws is not None:
            raise RuntimeError("Already connected")

        self._ws = await websockets.connect(self._url, **self._kwargs)
        return self


    async def close(self):
        if self._ws is not None:
            ws, self._ws = self._ws, None
            await ws.close()


    async def __aenter__(self):
        return await self.connect()


    async def __aexit__(self, exc_type, exc, tb):
        return await self.close()


    async def _ensure_websocket(self):
        if not self._ws:
            self._ws = await websockets.connect(self._url)


    async def send_message(self, method, params=None):
        if self._ws is None:
            raise RuntimeError("Client is not connected")

        self._id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": self._id,
            "method": method,
            "params": params or [],
        }

        await self._ws.send(json.dumps(payload))
        response = json.loads(await self._ws.recv())
        if "error" in response:
            raise RuntimeError(response["error"])

        return response["result"]


    async def job_ready(self, job_id, delay=0.5):
        LOGGER.debug("Waiting for job %d", job_id)
        while True:
            response = await self.send_message("core.get_jobs", [[["id", "=", job_id]]])
            job = response[0]
            if job["state"] in ("SUCCESS", "FAILED", "ABORTED"):
                if job["state"] != "SUCCESS":
                    raise RuntimeError(job.get("error") or job["state"])
                LOGGER.debug("Job %d completed successfully", job_id)
                return job["result"]
            LOGGER.debug("Job %d state: %s", job_id, job["state"])
            await asyncio.sleep(delay)


    async def login(self, api_key):
        response = await self.send_message("auth.login_with_api_key", [api_key])
        if not response:
            raise PermissionError(f"Failed to login: {response}")


    def read_file(file_path):
        with open(file_path, "r") as file:
            return file.read()


    async def upload_certificate(self, cert_name, cert_path, key_path):
        cert_data = TrueNasApi.read_file(cert_path)
        key_data = TrueNasApi.read_file(key_path)

        params = [
            {
                "name": cert_name,
                "create_type": "CERTIFICATE_CREATE_IMPORTED",
                "certificate": cert_data,
                "privatekey": key_data
            }
        ]

        job_id = await self.send_message("certificate.create", params)
        result = await self.job_ready(job_id)
        return result


    async def get_certificates(self):
        return await self.send_message("system.general.ui_certificate_choices", [])


    async def find_certificate(self, cert_name):
        cert_list = await self.get_certificates()
        for id, name in cert_list.items():
            if name == cert_name:
                return int(id)

        return 0


    async def delete_certificate(self, cert_id, force=False):
        job_id = await self.send_message("certificate.delete", [cert_id, force])
        result = await self.job_ready(job_id)


    async def set_default_certificate(self, cert_id):
        await self.send_message("system.general.update", [{ "ui_certificate": cert_id }])


    async def restart_ui(self, delay=0):
        await self.send_message("system.general.ui_restart", [delay])
