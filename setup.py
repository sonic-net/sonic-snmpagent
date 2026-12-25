import os

from setuptools import setup, find_packages

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'install-requirements.txt')) as f:
    lines = [line.partition('#')[0].strip() for line in f]
dependencies = [line for line in lines if line]

test_deps = [
    'mockredispy>=2.9.3',
    'pytest',
    'pytest-cov',
    'swsssdk>=2.0.1',
]

high_performance_deps = [
]

setup(
    name='asyncsnmp',
    install_requires=dependencies,
    setup_requires= [
        'pytest-runner',
        'wheel'
    ],
    tests_require=test_deps,
    version='2.1.0',
    packages=find_packages('src'),
    extras_require={
        'high_perf': high_performance_deps,
    },
    license='Apache 2.0',
    author='SONiC Team',
    author_email='linuxnetdev@microsoft.com',
    maintainer='Tom Booth',
    maintainer_email='thomasbo@microsoft.com',
    package_dir={'sonic_ax_impl': 'src/sonic_ax_impl',
                 'ax_interface': 'src/ax_interface'},
    package_data={'sonic_ax_impl': ['config/*.json',
                                    'bin/*',
                                    'systemd/*.service']},
    classifiers=[
        'Intended Audience :: Developers',
        'Operating System :: Linux',
        'Programming Language :: Python',
        'Programming Language :: Python :: 3.5',
    ],

)
