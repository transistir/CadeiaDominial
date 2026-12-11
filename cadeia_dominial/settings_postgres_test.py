"""Settings de teste no Postgres real (#419, parte 3).

A suíte Django roda em SQLite; estes settings apontam para um Postgres
descartável para os testes que simulam a constraint por-imóvel de produção.
Nenhuma credencial fica no arquivo — tudo vem de variáveis de ambiente com
defaults não sensíveis.

Como rodar com o container Postgres local (``cadeia419-pg``, porta 55432)::

    POSTGRES_PASSWORD=postgres POSTGRES_PORT=55432 \\
    venv/bin/python manage.py test \\
        dominial.tests.test_issue_419_concorrencia_postgres \\
        --settings=cadeia_dominial.settings_postgres_test

Variáveis reconhecidas: ``POSTGRES_DB`` (default ``cadeia_419_test``),
``POSTGRES_USER`` (default ``postgres``), ``POSTGRES_PASSWORD`` (sem default),
``POSTGRES_HOST`` (default ``127.0.0.1``) e ``POSTGRES_PORT`` (default
``5432``). O banco de teste é criado e destruído pelo próprio runner Django.
"""

import os

from .settings_test import *  # noqa

DATABASES = {'default': {
    'ENGINE': 'django.db.backends.postgresql',
    'NAME': os.environ.get('POSTGRES_DB', 'cadeia_419_test'),
    'USER': os.environ.get('POSTGRES_USER', 'postgres'),
    'PASSWORD': os.environ.get('POSTGRES_PASSWORD', ''),
    'HOST': os.environ.get('POSTGRES_HOST', '127.0.0.1'),
    'PORT': os.environ.get('POSTGRES_PORT', '5432'),
}}
