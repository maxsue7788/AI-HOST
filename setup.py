#!/usr/bin/env python
"""
Setup script for MultimodalMind - Multimodal AI Library
"""

from setuptools import setup, find_packages
import os

# Read README
with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

# Read requirements
def read_requirements(filename):
    with open(filename, "r") as f:
        return [line.strip() for line in f if line.strip() and not line.startswith("#")]

requirements = read_requirements("requirements.txt")

setup(
    name="multimodal-mind",
    version="0.1.0",
    author="MAX COULE",
    author_email="maxxue@163.com",
    description="Multimodal AI Library with Human-like Cognition",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/multimodal-mind/multimodal-mind",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Intended Audience :: Science/Research",
        "License :: Other/Proprietary License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
    ],
    python_requires=">=3.8",
    install_requires=requirements,
    extras_require={
        "dev": [
            "pytest>=6.0",
            "pytest-cov>=2.0",
            "black>=21.0",
            "isort>=5.0",
            "flake8>=4.0",
            "mypy>=0.900",
            "sphinx>=4.0",
            "sphinx-rtd-theme>=1.0",
        ],
        "gpu": [
            "torch>=2.0.0+cu118",
            "torchvision>=0.15.0+cu118",
            "torchaudio>=2.0.0+cu118",
        ],
        "multimodal": [
            "transformers>=4.21.0",
            "datasets>=2.4.0",
            "Pillow>=9.0.0",
            "opencv-python>=4.7.0",
            "ffmpeg-python>=0.2.0",
        ],
        "metaverse": [
            "websockets>=10.0",
            "aiohttp>=3.8.0",
            "cryptography>=3.4.0",
        ]
    },
    entry_points={
        "console_scripts": [
            "multimodal-mind=multimodal_mind.cli:main",
        ],
    },
)

