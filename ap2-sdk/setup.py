"""AP2 SDK - Agent Payments Protocol Software Development Kit"""
from setuptools import setup, find_packages

setup(
    name="ap2-sdk",
    version="0.1.0",
    description="Agent Payments Protocol SDK for building agentic commerce applications",
    author="AP2 Team",
    packages=find_packages(),
    install_requires=[
        "fastapi>=0.104.0",
        "sqlalchemy>=2.0.0",
        "cryptography>=41.0.0",
        "pydantic>=2.0.0",
        "httpx>=0.25.0",
        "python-jose>=3.3.0",
    ],
    python_requires=">=3.9",
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
)
