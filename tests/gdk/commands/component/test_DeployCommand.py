from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock
import pytest
import boto3
from botocore.stub import Stubber
from botocore.exceptions import ClientError

from gdk.commands.component.DeployCommand import DeployCommand
from gdk.aws_clients.Greengrassv2Client import Greengrassv2Client
from gdk.common.config.GDKProject import GDKProject


class DeployCommandTest(TestCase):
    @pytest.fixture(autouse=True)
    def __inject_fixtures(self, mocker):
        self.mocker = mocker
        self.mock_get_proj_config = self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=config(),
        )
        self.mocker.patch.object(
            GDKProject, "_get_recipe_file",
            return_value=Path(".").joinpath("recipe.json").resolve()
        )

        self.gg_client = boto3.client("greengrassv2", region_name="us-west-2")
        self.sts_client = boto3.client("sts", region_name="us-west-2")

        def _clients(*args, **kwargs):
            if args[0] == "greengrassv2":
                return self.gg_client
            elif args[0] == "sts":
                return self.sts_client

        self.mocker.patch("boto3.client", side_effect=_clients)
        self.gg_client_stub = Stubber(self.gg_client)
        self.sts_client_stub = Stubber(self.sts_client)
        self.gg_client_stub.activate()
        self.sts_client_stub.activate()
        self.sts_client_stub.add_response("get_caller_identity", {"Account": "123456789012"})

        boto3_ses = Mock()
        boto3_ses.get_partition_for_region.return_value = "aws"
        self.mocker.patch("boto3.Session", return_value=boto3_ses)

    def test_deploy_success(self):
        """Test successful deployment flow."""
        self.gg_client_stub.add_response(
            "get_component",
            {"recipeOutputFormat": "JSON", "recipe": b'{}', "tags": {}}
        )
        self.gg_client_stub.add_response(
            "create_deployment",
            {"deploymentId": "deploy-123", "iotJobId": "job-123"}
        )

        deploy = DeployCommand({})
        deploy.run()

        self.gg_client_stub.assert_no_pending_responses()

    def test_deploy_with_cli_args(self):
        """Test deployment with CLI argument overrides."""
        self.gg_client_stub.add_response(
            "get_component",
            {"recipeOutputFormat": "JSON", "recipe": b'{}', "tags": {}}
        )
        self.gg_client_stub.add_response(
            "create_deployment",
            {"deploymentId": "deploy-456"}
        )

        deploy = DeployCommand({
            "target_arn": "arn:aws:iot:us-west-2:123456789012:thinggroup/MyGroup",
            "deployment_name": "TestDeployment",
            "component_version": "2.0.0"
        })
        deploy.run()

        assert deploy.project_config.target_arn == "arn:aws:iot:us-west-2:123456789012:thinggroup/MyGroup"
        assert deploy.project_config.deployment_name == "TestDeployment"
        assert deploy.project_config.component_version == "2.0.0"

    def test_deploy_component_not_published(self):
        """Test error when component version doesn't exist."""
        self.gg_client_stub.add_client_error(
            "get_component",
            service_error_code="ResourceNotFoundException",
            service_message="Component not found"
        )

        deploy = DeployCommand({})
        with pytest.raises(ValueError, match="not found"):
            deploy.run()

    def test_deploy_target_not_found(self):
        """Test error when target doesn't exist."""
        self.gg_client_stub.add_response(
            "get_component",
            {"recipeOutputFormat": "JSON", "recipe": b'{}', "tags": {}}
        )
        self.gg_client_stub.add_client_error(
            "create_deployment",
            service_error_code="ResourceNotFoundException",
            service_message="Target not found"
        )

        deploy = DeployCommand({})
        with pytest.raises(ClientError):
            deploy.run()

    def test_deploy_permission_denied(self):
        """Test error when permission is denied."""
        self.gg_client_stub.add_response(
            "get_component",
            {"recipeOutputFormat": "JSON", "recipe": b'{}', "tags": {}}
        )
        self.gg_client_stub.add_client_error(
            "create_deployment",
            service_error_code="AccessDeniedException",
            service_message="Access denied"
        )

        deploy = DeployCommand({})
        with pytest.raises(ClientError):
            deploy.run()


class DeployCommandMissingConfigTest(TestCase):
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

    def test_deploy_missing_target_arn(self):
        """Test error when target ARN is missing."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=config_no_target(),
        )

        with pytest.raises(ValueError, match="Target ARN is required"):
            DeployCommand({})

    def test_deploy_invalid_target_arn(self):
        """Test error when target ARN format is invalid."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=config_invalid_arn(),
        )

        with pytest.raises(ValueError, match="Invalid target ARN format"):
            DeployCommand({})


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


def config_no_target():
    return {
        "component": {
            "com.example.HelloWorld": {
                "author": "TestAuthor",
                "version": "1.0.0",
                "build": {"build_system": "zip"},
                "publish": {"bucket": "default", "region": "us-west-2"},
                "deploy": {}
            }
        },
        "gdk_version": "1.0.0",
    }


def config_invalid_arn():
    return {
        "component": {
            "com.example.HelloWorld": {
                "author": "TestAuthor",
                "version": "1.0.0",
                "build": {"build_system": "zip"},
                "publish": {"bucket": "default", "region": "us-west-2"},
                "deploy": {
                    "target_arn": "invalid-arn-format"
                }
            }
        },
        "gdk_version": "1.0.0",
    }
