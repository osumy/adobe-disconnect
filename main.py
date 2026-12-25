"""Compatibility entry point for existing service installations."""

import asyncio

from adobe_disconnect.app import main

if __name__ == "__main__":
    asyncio.run(main())
