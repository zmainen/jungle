"""Setup script for Jungle Viewer."""
from setuptools import setup, find_packages

setup(
    name="jungle-viewer",
    version="0.1.0",
    description="Multi-source conversation browser and analyzer",
    author="Zach",
    packages=find_packages(),
    py_modules=['cli', 'config_loader'],
    install_requires=[
        'click>=8.1.0',
        'click-log>=0.4.0',
        'rich>=13.0.0',
        'pyyaml>=6.0',
        'python-dotenv>=1.0.0',
        'streamlit>=1.28.0',
        'openai>=1.0.0',
        'pandas>=2.0.0',
        'plotly>=5.17.0',
        'scikit-learn>=1.3.0',
        'nltk>=3.8.0',
        'numpy>=1.24.0',
        'python-dateutil>=2.8.2',
        'google-auth>=2.16.0',
        'google-auth-oauthlib>=1.0.0',
        'google-auth-httplib2>=0.1.0',
        'google-api-python-client>=2.80.0',
    ],
    entry_points={
        'console_scripts': [
            'jungle=cli:cli',
        ],
    },
    python_requires='>=3.8',
)
