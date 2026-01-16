from pathlib import Path
from unittest import TestCase, mock
from unittest.mock import call

import pytest

from gdk.aws_clients.Greengrassv2Client import Greengrassv2Client
from botocore.stub import Stubber
import boto3


class Greengrassv2ClientTest(TestCase):
    @pytest.fixture(autouse=True)
    def __inject_fixtures(self, mocker):
        self.mocker = mocker
        self.project_config = {
            "account_number": "1234",
            "component_name": "c_name",
            "region": "test-region",
            "publish_recipe_file": Path("some-recipe.yaml"),
            "component_version": "1.0.0",
        }
        self.client = boto3.client("greengrassv2", region_name="region")
        self.mocker.patch("boto3.client", return_value=self.client)
        self.mock_ggv2_client = Stubber(self.client)
        self.mock_ggv2_client.activate()

    def test_get_next_patch_component_version(self):
        response = {"componentVersions": [{"componentVersion": "1.0.4"}, {"componentVersion": "1.0.1"}]}
        ggv2 = Greengrassv2Client("region")
        c_arn = "arn:aws:greengrass:test-region:1234:components:c_name"
        self.mock_ggv2_client.add_response("list_component_versions", response, {"arn": c_arn})

        highest_component_version = ggv2.get_highest_cloud_component_version(c_arn)
        assert highest_component_version == "1.0.4"

    def test_get_next_patch_component_version_no_components(self):
        ggv2 = Greengrassv2Client("region")
        c_arn = "arn:aws:greengrass:test-region:1234:components:c_name"
        self.mock_ggv2_client.add_response("list_component_versions", {"componentVersions": []}, {"arn": c_arn})

        highest_component_version = ggv2.get_highest_cloud_component_version(c_arn)
        assert highest_component_version is None

    def test_get_next_patch_component_version_exception(self):
        ggv2 = Greengrassv2Client("_region")
        c_arn = "arn:aws:greengrass:test-region:1234:components:c_name"
        self.mock_ggv2_client.add_client_error("list_component_versions", service_error_code="500")
        with pytest.raises(Exception) as e:
            ggv2.get_highest_cloud_component_version(c_arn)
        assert "An error occurred (500) when calling the ListComponentVersions operation" in e.value.args[0]

    def test_create_gg_component(self):
        ggv2 = Greengrassv2Client("region")
        response = {
            "componentName": "some",
            "componentVersion": "1.0.0",
            "creationTimestamp": "2023-10-10",
            "status": {"componentState": "DEPLOYABLE"},
        }
        self.mock_ggv2_client.add_response("create_component_version", response, {"inlineRecipe": "some-recipe-content"})

        with mock.patch("builtins.open", mock.mock_open(read_data="some-recipe-content")) as mock_file:
            ggv2.create_gg_component(Path("some-recipe.yaml"))
            assert mock_file.call_args_list == [call(Path("some-recipe.yaml"), "r", encoding="utf-8")]

        self.mock_ggv2_client.assert_no_pending_responses()

    def test_create_gg_component_exception(self):
        greengrass_client = Greengrassv2Client("region")
        self.mock_ggv2_client.add_client_error("create_component_version", service_error_code="400")

        with mock.patch("builtins.open", mock.mock_open(read_data="some-recipe-content")):
            with pytest.raises(Exception) as e:
                greengrass_client.create_gg_component(Path("some-recipe.yaml"))
            assert "An error occurred (400) when calling the CreateComponentVersion operation" in e.value.args[0]

        self.mock_ggv2_client.assert_no_pending_responses()

    def test_create_deployment_success(self):
        """Test successful deployment creation."""
        ggv2 = Greengrassv2Client("region")
        response = {"deploymentId": "deploy-123", "iotJobId": "job-123"}
        expected_params = {
            "targetArn": "arn:aws:iot:us-west-2:123456789012:thing/MyThing",
            "components": {"MyComponent": {"componentVersion": "1.0.0"}}
        }
        self.mock_ggv2_client.add_response("create_deployment", response, expected_params)

        result = ggv2.create_deployment(
            target_arn="arn:aws:iot:us-west-2:123456789012:thing/MyThing",
            component_name="MyComponent",
            component_version="1.0.0"
        )

        assert result["deploymentId"] == "deploy-123"
        self.mock_ggv2_client.assert_no_pending_responses()

    def test_create_deployment_with_name(self):
        """Test deployment creation with deployment name."""
        ggv2 = Greengrassv2Client("region")
        response = {"deploymentId": "deploy-456"}
        expected_params = {
            "targetArn": "arn:aws:iot:us-west-2:123456789012:thinggroup/MyGroup",
            "components": {"MyComponent": {"componentVersion": "2.0.0"}},
            "deploymentName": "TestDeployment"
        }
        self.mock_ggv2_client.add_response("create_deployment", response, expected_params)

        result = ggv2.create_deployment(
            target_arn="arn:aws:iot:us-west-2:123456789012:thinggroup/MyGroup",
            component_name="MyComponent",
            component_version="2.0.0",
            deployment_name="TestDeployment"
        )

        assert result["deploymentId"] == "deploy-456"
        self.mock_ggv2_client.assert_no_pending_responses()

    def test_create_deployment_with_policies(self):
        """Test deployment creation with deployment policies."""
        ggv2 = Greengrassv2Client("region")
        response = {"deploymentId": "deploy-789"}
        policies = {
            "failureHandlingPolicy": "ROLLBACK",
            "componentUpdatePolicy": {"timeoutInSeconds": 60}
        }
        expected_params = {
            "targetArn": "arn:aws:iot:us-west-2:123456789012:thing/MyThing",
            "components": {"MyComponent": {"componentVersion": "1.0.0"}},
            "deploymentPolicies": policies
        }
        self.mock_ggv2_client.add_response("create_deployment", response, expected_params)

        result = ggv2.create_deployment(
            target_arn="arn:aws:iot:us-west-2:123456789012:thing/MyThing",
            component_name="MyComponent",
            component_version="1.0.0",
            deployment_policies=policies
        )

        assert result["deploymentId"] == "deploy-789"
        self.mock_ggv2_client.assert_no_pending_responses()

    def test_create_deployment_error(self):
        """Test deployment creation error handling."""
        ggv2 = Greengrassv2Client("region")
        self.mock_ggv2_client.add_client_error(
            "create_deployment",
            service_error_code="ResourceNotFoundException"
        )

        with pytest.raises(Exception) as e:
            ggv2.create_deployment(
                target_arn="arn:aws:iot:us-west-2:123456789012:thing/NonExistent",
                component_name="MyComponent",
                component_version="1.0.0"
            )
        assert "ResourceNotFoundException" in str(e.value)

    def test_component_version_exists_true(self):
        """Test component version exists returns True."""
        ggv2 = Greengrassv2Client("region")
        component_arn = "arn:aws:greengrass:us-west-2:123456789012:components:MyComponent:versions:1.0.0"
        self.mock_ggv2_client.add_response(
            "get_component",
            {"recipeOutputFormat": "JSON", "recipe": b'{}', "tags": {}},
            {"arn": component_arn}
        )

        result = ggv2.component_version_exists(component_arn)
        assert result is True
        self.mock_ggv2_client.assert_no_pending_responses()

    def test_component_version_exists_false(self):
        """Test component version exists returns False when not found."""
        ggv2 = Greengrassv2Client("region")
        component_arn = "arn:aws:greengrass:us-west-2:123456789012:components:MyComponent:versions:1.0.0"
        self.mock_ggv2_client.add_client_error(
            "get_component",
            service_error_code="ResourceNotFoundException"
        )

        result = ggv2.component_version_exists(component_arn)
        assert result is False
