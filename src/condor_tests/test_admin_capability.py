#!/usr/bin/env pytest

import os
import logging
import platform
import time
from pathlib import Path
import htcondor2 as htcondor

from ornithology import (
    config,
    standup,
    action,
    Condor,
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

@standup
def condor(test_dir):
    with Condor(
        local_dir=test_dir / "condor",
        config={
            "COLLECTOR.ALLOW_ADMINISTRATOR": "$(ALLOW_ADMINISTRATOR) joe@here",
            "MASTER_NAME": "test@here",
            "STARTD_NAME": "test@here",
            "MASTER.SEC_READ_AUTHENTICATION": "REQUIRED",
            "MASTER.ALLOW_READ": "$(ALLOW_DAEMON)",
        },
    ) as condor:
        yield condor

@action
def token(condor):
    # Signing a token reads the pool signing key, which only the daemons'
    # user may read.
    rv = condor.run_privileged_command(
        ["condor_token_create", "-identity", "joe@here"]
    )
    assert rv.returncode == 0

    # The tools below run as the user running the test, so the token goes
    # in that user's token directory: condor_token_create's own -token
    # option would put it in the directory of the user that signed it.
    cp = condor.run_command(["condor_config_val", "SEC_TOKEN_DIRECTORY"])
    if cp.returncode == 0 and cp.stdout.strip():
        token_dir = Path(cp.stdout.strip())
    else:
        # Not set: the tools use this default.
        token_dir = Path.home() / ".condor" / "tokens.d"
    token_dir.mkdir(parents=True, exist_ok=True)
    token_file = token_dir / "joe"
    token_file.write_text(rv.stdout.strip() + "\n")
    token_file.chmod(0o600)
    return True

class TestAdminCapability:
    def test_reconfig(self, condor, token):
        # Ugh. The master waits for 5 seconds before sending its ad to
        # the collector, and Ornithology doesn't wait for the master ad
        # to appear before assuming the installation is up and ready for
        # use.
        time.sleep(5)

        # Override SEC_PASSWORD_DIRECTORY so that condor_reconfig doesn't
        #   have access to the POOL signing key.
        # Override SEC_CLIENT_AUTHENTICATION_METHODS so that our special
        #   IDToken is used for authentication.
        # Override MASTER_ADDRESS_FILE so that condor_config_val has to
        #   query the collector to locate the master.
        rv = condor.run_command(
            ["env", "_condor_SEC_PASSWORD_DIRECTORY=/nothere",
                "_condor_SEC_CLIENT_AUTHENTICATION_METHODS=IDTOKEN",
                "_condor_MASTER_ADDRESS_FILE=/nothere",
                "condor_reconfig", "-name", "test@here"]
        )
        assert rv.returncode == 0

    def test_drain(self, condor, token):
        # Override SEC_PASSWORD_DIRECTORY so that condor_drain doesn't
        #   have access to the POOL signing key.
        # Override SEC_CLIENT_AUTHENTICATION_METHODS so that our special
        #   IDToken is used for authentication.
        # Override STARTD_ADDRESS_FILE so that condor_drain has to
        #   query the collector to locate the startd.
        rv = condor.run_command(
            ["env", "_condor_SEC_PASSWORD_DIRECTORY=/nothere",
                "_condor_SEC_CLIENT_AUTHENTICATION_METHODS=IDTOKEN",
                "_condor_STARTD_ADDRESS_FILE=/nothere",
                "condor_drain", "-debug", "slot1@test@here"]
        )
        assert rv.returncode == 0

    def test_config_val(self, condor, token):
        # Ugh. The master waits for 5 seconds before sending its ad to
        # the collector, and Ornithology doesn't wait for the master ad
        # to appear before assuming the installation is up and ready for
        # use.
        time.sleep(5)

        # Override SEC_PASSWORD_DIRECTORY so that condor_reconfig doesn't
        #   have access to the POOL signing key.
        # Override SEC_CLIENT_AUTHENTICATION_METHODS so that our special
        #   IDToken is used for authentication.
        # Override MASTER_ADDRESS_FILE so that condor_config_val has to
        #   query the collector to locate the master.
        rv = condor.run_command(
            ["env", "_condor_SEC_PASSWORD_DIRECTORY=/nothere",
                "_condor_SEC_CLIENT_AUTHENTICATION_METHODS=IDTOKEN",
                "_condor_MASTER_ADDRESS_FILE=/nothere",
                "condor_config_val", "-name", "test@here", "LOG"]
        )
        assert rv.returncode == 0
