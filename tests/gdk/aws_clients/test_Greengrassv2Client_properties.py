"""Property-based tests for Greengrassv2Client.

These tests validate universal properties across randomly generated inputs.
"""
from unittest import TestCase
from unittest.mock import Mock, patch
import pytest
from hypothesis import given, strategies as st, settings
import boto3
from botocore.stub import Stubber

from gdk.aws_clients.Greengrassv2Client import Greengrassv2Client


# Generators
valid_partition = st.sampled_from(["aws", "aws-cn", "aws-us-gov"])
valid_region = st.from_regex(r"[a-z]{2}-[a-z]+-[0-9]", fullmatch=True)
valid_account = st.from_regex(r"[0-9]{12}", fullmatch=True)
valid_resource_name = st.text(
    min_size=1, max_size=20,
    alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters="-_.")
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

valid_component_name = st.text(
    min_size=1, max_size=50,
    alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters=".-_")
).filter(lambda s: len(s) > 0 and s[0].isalpha())

valid_version = st.from_regex(r"[0-9]+\.[0-9]+\.[0-9]+", fullmatch=True)

valid_deployment_name = st.text(
    min_size=1, max_size=50,
    alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters=" -_")
).filter(lambda s: len(s.strip()) > 0)


class TestProperty4ApiParameterConstruction(TestCase):
    """
    Property 4: API Parameter Construction
    
    For any valid ComponentDeployConfiguration, the create_deployment method SHALL
    produce API parameters containing:
    - targetArn equal to the configured target ARN
    - components dictionary with the component name as key and version as nested value
    - deploymentName if and only if a deployment name is configured
    - deploymentPolicies if and only if policies are configured
    
    **Validates: Requirements 6.1, 7.1**
    """

    @pytest.fixture(autouse=True)
    def __inject_fixtures(self, mocker):
        self.mocker = mocker
        self.client = boto3.client("greengrassv2", region_name="us-west-2")
        self.mocker.patch("boto3.client", return_value=self.client)
        self.stub = Stubber(self.client)
        self.stub.activate()

    @given(
        target_arn=valid_target_arn,
        component_name=valid_component_name,
        component_version=valid_version,
    )
    @settings(max_examples=50)
    def test_basic_params_always_included(self, target_arn, component_name, component_version):
        """targetArn and components should always be in API params."""
        ggv2 = Greengrassv2Client("us-west-2")

        # Capture the actual params sent to the API
        captured_params = {}

        def capture_params(**kwargs):
            captured_params.update(kwargs)
            return {"deploymentId": "test-id"}

        with patch.object(ggv2.client, 'create_deployment', side_effect=capture_params):
            ggv2.create_deployment(
                target_arn=target_arn,
                component_name=component_name,
                component_version=component_version,
            )

        assert captured_params["targetArn"] == target_arn
        assert component_name in captured_params["components"]
        assert captured_params["components"][component_name]["componentVersion"] == component_version
        assert "deploymentName" not in captured_params
        assert "deploymentPolicies" not in captured_params

    @given(
        target_arn=valid_target_arn,
        component_name=valid_component_name,
        component_version=valid_version,
        deployment_name=valid_deployment_name,
    )
    @settings(max_examples=50)
    def test_deployment_name_included_when_provided(
        self, target_arn, component_name, component_version, deployment_name
    ):
        """deploymentName should be included if and only if provided."""
        ggv2 = Greengrassv2Client("us-west-2")

        captured_params = {}

        def capture_params(**kwargs):
            captured_params.update(kwargs)
            return {"deploymentId": "test-id"}

        with patch.object(ggv2.client, 'create_deployment', side_effect=capture_params):
            ggv2.create_deployment(
                target_arn=target_arn,
                component_name=component_name,
                component_version=component_version,
                deployment_name=deployment_name,
            )

        assert captured_params["deploymentName"] == deployment_name

    @given(
        target_arn=valid_target_arn,
        component_name=valid_component_name,
        component_version=valid_version,
        failure_policy=st.sampled_from(["ROLLBACK", "DO_NOTHING"]),
    )
    @settings(max_examples=50)
    def test_deployment_policies_included_when_provided(
        self, target_arn, component_name, component_version, failure_policy
    ):
        """deploymentPolicies should be included if and only if provided."""
        ggv2 = Greengrassv2Client("us-west-2")
        policies = {"failureHandlingPolicy": failure_policy}

        captured_params = {}

        def capture_params(**kwargs):
            captured_params.update(kwargs)
            return {"deploymentId": "test-id"}

        with patch.object(ggv2.client, 'create_deployment', side_effect=capture_params):
            ggv2.create_deployment(
                target_arn=target_arn,
                component_name=component_name,
                component_version=component_version,
                deployment_policies=policies,
            )

        assert captured_params["deploymentPolicies"] == policies
