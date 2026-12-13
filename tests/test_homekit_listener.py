"""Run the real startup function without HAP or hardware; inspect its socket binding."""
import ast
import asyncio
import os
from pathlib import Path
import socket
import tempfile
import unittest


class ListenerTest(unittest.TestCase):
    def test_startup_listens_beyond_initial_lan_address(self):
        tree = ast.parse((Path(__file__).resolve().parents[1] / 'tinylight/homekit.py').read_text())
        startup = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'amain')
        observed = []

        class StopStartup(Exception):
            pass

        def driver(**kwargs):
            # Model HAP's default: listen_address falls back to its selected address.
            with socket.socket() as listener:
                listener.bind((kwargs.get('listen_address', '127.0.0.1'), 0))
                observed.append(listener.getsockname()[0])
            raise StopStartup

        with tempfile.TemporaryDirectory() as state:
            scope = dict(os=os, asyncio=asyncio, STATE_DIR=state,
                         AccessoryDriver=driver, DnsSdAdvertiser=lambda: None)
            exec(compile(ast.Module(body=[startup], type_ignores=[]), '<startup>', 'exec'), scope)
            with self.assertRaises(StopStartup):
                asyncio.run(scope['amain']())
        self.assertEqual(observed, ['0.0.0.0'])


if __name__ == '__main__':
    unittest.main()
