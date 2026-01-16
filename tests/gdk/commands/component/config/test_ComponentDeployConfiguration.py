from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock
import pytest
import boto3
from botocore.stub import Stubber

from gdk.commands.component.config.ComponentDeployConfiguration import (
    ComponentDeployConfiguration,
    TARGET_ARN_PATTERN,
)
from gdk.common.config.GDKProject import GDKProject


class ComponentDeployConfigurationTest(TestCase):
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

    def test_config_from_file(self):
        """Test configuration loaded from gdk-config.json."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=config_full(),
        )

        config = ComponentDeployConfiguration({})

        assert config.target_arn == "arn:aws:iot:us-west-2:123456789012:thing/MyThing"
        assert config.deployment_name == "MyDeployment"
        assert config.component_version == "1.0.0"
        assert config.region == "us-west-2"

    def test_cli_args_override_config(self):
        """Test CLI arguments take precedence over config file."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=config_full(),
        )

        config = ComponentDeployConfiguration({
            "target_arn": "arn:aws:iot:us-east-1:999999999999:thinggroup/CliGroup",
            "deployment_name": "CliDeployment",
            "component_version": "2.0.0"
        })

        assert config.target_arn == "arn:aws:iot:us-east-1:999999999999:thinggroup/CliGroup"
        assert config.deployment_name == "CliDeployment"
        assert config.component_version == "2.0.0"

    def test_missing_target_arn_error(self):
        """Test error when target ARN is missing."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=config_no_deploy(),
        )

        with pytest.raises(ValueError, match="Target ARN is required"):
            ComponentDeployConfiguration({})

    def test_invalid_target_arn_error(self):
        """Test error when target ARN format is invalid."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=config_no_deploy(),
        )

        with pytest.raises(ValueError, match="Invalid target ARN format"):
            ComponentDeployConfiguration({
                "target_arn": "not-a-valid-arn"
            })

    def test_deployment_policies_parsing(self):
        """Test deployment policies are correctly parsed."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=config_with_policies(),
        )

        config = ComponentDeployConfiguration({})

        assert config.deployment_policies is not None
        assert config.deployment_policies["failureHandlingPolicy"] == "ROLLBACK"
        assert config.deployment_policies["componentUpdatePolicy"]["timeoutInSeconds"] == 60
        assert config.deployment_policies["componentUpdatePolicy"]["action"] == "NOTIFY_COMPONENTS"

    def test_no_deployment_policies(self):
        """Test when no deployment policies are configured."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=config_full(),
        )

        config = ComponentDeployConfiguration({})
        assert config.deployment_policies is None

    def test_next_patch_version_resolution(self):
        """Test NEXT_PATCH version resolution."""
        self.mocker.patch(
            "gdk.common.configuration.get_configuration",
            return_value=config_next_patch(),
        )

        self.mocker.patch(
            "gdk.aws_clients.Greengrassv2Client.Greengrassv2Client.get_highest_cloud_component_version",
            return_value="1.2.3"
        )

        config = ComponentDeployConfiguration({})
        assert config.component_version == "1.2.3"


class TargetArnValidationTest(TestCase):
    """Test target ARN pattern validation."""

    def test_valid_thing_arn(self):
        arn = "arn:aws:iot:us-west-2:123456789012:thing/MyThing"
        assert TARGET_ARN_PATTERN.match(arn) is not None

    def test_valid_thinggroup_arn(self):
        arn = "arn:aws:iot:us-east-1:123456789012:thinggroup/MyGroup"
        assert TARGET_ARN_PATTERN.match(arn) is not None

    def test_valid_china_partition(self):
        arn = "arn:aws-cn:iot:cn-north-1:123456789012:thing/MyThing"
        assert TARGET_ARN_PATTERN.match(arn) is not None

    def test_valid_govcloud_partition(self):
        arn = "arn:aws-us-gov:iot:us-gov-west-1:123456789012:thinggroup/MyGroup"
        assert TARGET_ARN_PATTERN.match(arn) is not None

    def test_invalid_service(self):
        arn = "arn:aws:s3:us-west-2:123456789012:bucket/MyBucket"
        assert TARGET_ARN_PATTERN.match(arn) is None

    def test_invalid_resource_type(self):
        arn = "arn:aws:iot:us-west-2:123456789012:certificate/abc123"
        assert TARGET_ARN_PATTERN.match(arn) is None

    def test_empty_string(self):
        assert TARGET_ARN_PATTERN.match("") is None

    def test_random_string(self):
        assert TARGET_ARN_PATTERN.match("not-an-arn") is None


def config_full():
    return {
        "component": {
            "com.example.HelloWorld": {
                "author": "TestAuthor",
                "version": "1.0.0",
                "build": {"build_system": "zip"},
                "publish": {"bucket": "default", "region": "us-west-2"},
                "deploy": {
                    "target_arn": "arn:aws:iot:us-west-2:123456789012:thing/MyThing",
                    "deployment_name": "MyDeployment"
                }
            }
        },
        "gdk_version": "1.0.0",
    }


def config_no_deploy():
    return {
        "component": {
            "com.example.HelloWorld": {
                "author": "TestAuthor",
                "version": "1.0.0",
                "build": {"build_system": "zip"},
                "publish": {"bucket": "default", "region": "us-west-2"},
            }
        },
        "gdk_version": "1.0.0",
    }


def config_with_policies():
    return {
        "component": {
            "com.example.HelloWorld": {
                "author": "TestAuthor",
                "version": "1.0.0",
                "build": {"build_system": "zip"},
                "publish": {"bucket": "default", "region": "us-west-2"},
                "deploy": {
                    "target_arn": "arn:aws:iot:us-west-2:123456789012:thing/MyThing",
                    "deployment_policies": {
                        "failure_handling_policy": "ROLLBACK",
                        "component_update_policy": {
                            "timeout_in_seconds": 60,
                            "action": "NOTIFY_COMPONENTS"
                        }
                    }
                }
            }
        },
        "gdk_version": "1.0.0",
    }


def config_next_patch():
    return {
        "component": {
            "com.example.HelloWorld": {
                "author": "TestAuthor",
                "version": "NEXT_PATCH",
                "build": {"build_system": "zip"},
                "publish": {"bucket": "default", "region": "us-west-2"},
                "deploy": {
                    "target_arn": "arn:aws:iot:us-west-2:123456789012:thing/MyThing"
                }
            }
        },
        "gdk_version": "1.0.0",
    }
