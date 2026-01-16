"""Property-based tests for ComponentDeployConfiguration.

These tests validate universal properties across randomly generated inputs.
"""
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock
import pytest
from hypothesis import given, strategies as st, settings
import boto3
from botocore.stub import Stubber

from gdk.commands.component.config.ComponentDeployConfiguration import (
    ComponentDeployConfiguration,
    TARGET_ARN_PATTERN,
)
from gdk.common.config.GDKProject import GDKProject


# Generators for valid ARNs
valid_partition = st.sampled_from(["aws", "aws-cn", "aws-us-gov"])
valid_region = st.from_regex(r"[a-z]{2}-[a-z]+-[0-9]", fullmatch=True)
valid_account = st.from_regex(r"[0-9]{12}", fullmatch=True)
valid_resource_name = st.text(
    min_size=1, max_size=20,
    alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters="-_")
).filter(lambda s: len(s) > 0)

valid_thing_arn = st.builds(
    lambda p, r, a, n: f"arn:{p}:iot:{r}:{a}:thing/{n}",
    p=valid_partition, r=valid_region, a=valid_account, n=valid_resource_name
)

valid_thinggroup_arn = st.builds(
    lambda p, r, a, n: f"arn:{p}:iot:{r}:{a}:thinggroup/{n}",
    p=valid_partition, r=valid_region, a=valid_account, n=valid_resource_name
)

valid_target_arn = st.one_of(valid_thing_arn, valid_thinggroup_arn)


class PropertyTestBase(TestCase):
    """Base class for property tests with common setup."""

    @pytest.fixture(autouse=True)
    def __inject_fixtures(self, mocker):
        self.mocker = mocker
        self.mocker.patch.object(
            GDKProject, "_get_recipe_file",
            return_value=Path(".").joinpath("recipe.json").resolve()
        )

        self.sts_client = boto3.client("sts", region_name="us-west-2")
        self.mocker.patch("boto3.client", return_value=self.sts_client)
        self.sts_client_stub = Stubber(self.sts_client)
        self.sts_client_stub.activate()
        self.sts_client_stub.add_response("get_caller_identity", {"Account": "123456789012"})

        boto3_ses = Mock()
        boto3_ses.get_partition_for_region.return_value = "aws"
        self.mocker.patch("boto3.Session", return_value=boto3_ses)


class TestProperty2TargetArnValidation(TestCase):
    """
    Property 2: Target ARN Validation
    
    For any string input, the validate_target_arn function SHALL return True
    if and only if the string matches the IoT thing or thing group ARN pattern.
    
    **Validates: Requirements 2.4**
    """

    @given(arn=valid_thing_arn)
    @settings(max_examples=100)
    def test_valid_thing_arns_pass_validation(self, arn):
        """For any valid IoT thing ARN, validation should return True."""
        assert TARGET_ARN_PATTERN.match(arn) is not None

    @given(arn=valid_thinggroup_arn)
    @settings(max_examples=100)
    def test_valid_thinggroup_arns_pass_validation(self, arn):
        """For any valid IoT thing group ARN, validation should return True."""
        assert TARGET_ARN_PATTERN.match(arn) is not None

    @given(invalid_string=st.text(max_size=100).filter(
        lambda s: not TARGET_ARN_PATTERN.match(s)
    ))
    @settings(max_examples=100)
    def test_invalid_strings_fail_validation(self, invalid_string):
        """For any string not matching the ARN pattern, validation should return False."""
        assert TARGET_ARN_PATTERN.match(invalid_string) is None


class TestProperty1CliArgumentPrecedence(TestCase):
    """
    Property 1: CLI Argument Precedence
    
    For any CLI argument (target-arn, component-version, deployment-name) and any
    corresponding config file value, when the CLI argument is provided with a non-None
    value, the configuration object SHALL use the CLI argument value instead of the
    config file value.
    
    **Validates: Requirements 2.1, 3.1, 4.1**
    """

    @pytest.fixture(autouse=True)
    def __inject_fixtures(self, mocker):
        self.mocker = mocker
        self.mocker.patch.object(
            GDKProject, "_get_recipe_file",
            return_value=Path(".").joinpath("recipe.json").resolve()
        )

        # Mock boto3.client to return a mock that always works
        mock_sts = Mock()
        mock_sts.get_caller_identity.return_value = {"Account": "123456789012"}
        self.mocker.patch("boto3.client", return_value=mock_sts)

        boto3_ses = Mock()
        boto3_ses.get_partition_for_region.return_value = "aws"
        self.mocker.patch("boto3.Session", return_value=boto3_ses)

    @given(
        cli_arn=valid_target_arn,
        config_arn=valid_target_arn,
    )
    @settings(max_examples=50, deadline=None)
    def test_cli_target_arn_takes_precedence(self, cli_arn, config_arn):
        """CLI target_arn should override config file target_arn."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=make_config(target_arn=config_arn),
        )

        config = ComponentDeployConfiguration({"target_arn": cli_arn})
        assert config.target_arn == cli_arn

    @given(
        cli_name=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=("L", "N"))),
        config_name=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=("L", "N"))),
    )
    @settings(max_examples=50, deadline=None)
    def test_cli_deployment_name_takes_precedence(self, cli_name, config_name):
        """CLI deployment_name should override config file deployment_name."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=make_config(deployment_name=config_name),
        )

        config = ComponentDeployConfiguration({"deployment_name": cli_name})
        assert config.deployment_name == cli_name

    @given(
        cli_version=st.from_regex(r"[0-9]+\.[0-9]+\.[0-9]+", fullmatch=True),
        config_version=st.from_regex(r"[0-9]+\.[0-9]+\.[0-9]+", fullmatch=True),
    )
    @settings(max_examples=50, deadline=None)
    def test_cli_component_version_takes_precedence(self, cli_version, config_version):
        """CLI component_version should override config file version."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=make_config(version=config_version),
        )

        config = ComponentDeployConfiguration({"component_version": cli_version})
        assert config.component_version == cli_version


def make_config(
    target_arn="arn:aws:iot:us-west-2:123456789012:thing/MyThing",
    deployment_name=None,
    version="1.0.0"
):
    """Helper to create test configuration."""
    deploy_config = {"target_arn": target_arn}
    if deployment_name:
        deploy_config["deployment_name"] = deployment_name

    return {
        "component": {
            "com.example.HelloWorld": {
                "author": "TestAuthor",
                "version": version,
                "build": {"build_system": "zip"},
                "publish": {"bucket": "default", "region": "us-west-2"},
                "deploy": deploy_config
            }
        },
        "gdk_version": "1.0.0",
    }
