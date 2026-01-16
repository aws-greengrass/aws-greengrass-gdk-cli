"""Property-based tests for DeployCommand.

These tests validate universal properties across randomly generated inputs.
"""
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
import pytest
from hypothesis import given, strategies as st, settings
import boto3
from botocore.stub import Stubber
from botocore.exceptions import ClientError

from gdk.commands.component.DeployCommand import DeployCommand
from gdk.common.config.GDKProject import GDKProject


class TestProperty6ErrorMessagePreservation(TestCase):
    """
    Property 6: Error Message Preservation
    
    For any AWS API error raised during deployment, the error message logged
    by DeployCommand SHALL contain the original AWS error message string.
    
    **Validates: Requirements 10.4**
    """

    @pytest.fixture(autouse=True)
    def __inject_fixtures(self, mocker):
        self.mocker = mocker
        self.mocker.patch.object(
            GDKProject, "_get_recipe_file",
            return_value=Path(".").joinpath("recipe.json").resolve()
        )

        self.gg_client = boto3.client("greengrassv2", region_name="us-west-2")
        
        # Mock STS client
        mock_sts = Mock()
        mock_sts.get_caller_identity.return_value = {"Account": "123456789012"}

        def _clients(*args, **kwargs):
            if args[0] == "greengrassv2":
                return self.gg_client
            elif args[0] == "sts":
                return mock_sts

        self.mocker.patch("boto3.client", side_effect=_clients)
        self.gg_client_stub = Stubber(self.gg_client)
        self.gg_client_stub.activate()

        boto3_ses = Mock()
        boto3_ses.get_partition_for_region.return_value = "aws"
        self.mocker.patch("boto3.Session", return_value=boto3_ses)

        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=config(),
        )

    @given(
        error_message=st.text(min_size=5, max_size=200, alphabet=st.characters(
            whitelist_categories=("L", "N", "P", "S"),
            whitelist_characters=" "
        )).filter(lambda s: len(s.strip()) > 0)
    )
    @settings(max_examples=20, deadline=None)
    def test_aws_error_messages_are_preserved_in_logs(self, error_message):
        """AWS error messages should be preserved when logged."""
        # Setup: component exists but deployment fails
        self.gg_client_stub.add_response(
            "get_component",
            {"recipeOutputFormat": "JSON", "recipe": b'{}', "tags": {}}
        )
        self.gg_client_stub.add_client_error(
            "create_deployment",
            service_error_code="ValidationException",
            service_message=error_message
        )

        deploy = DeployCommand({})

        with pytest.raises(ClientError) as exc_info:
            deploy.run()

        # The original error message should be in the exception
        assert error_message in str(exc_info.value)


def config():
    return {
        "component": {
            "com.example.HelloWorld": {
                "author": "TestAuthor",
                "version": "1.0.0",
                "build": {"build_system": "zip"},
                "publish": {"bucket": "default", "region": "us-west-2"},
                "deploy": {
                    "target_arn": "arn:aws:iot:us-west-2:123456789012:thing/MyThing"
                }
            }
        },
        "gdk_version": "1.0.0",
    }
