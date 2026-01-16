import re
import logging
from typing import Optional
import boto3
from gdk.common.config.GDKProject import GDKProject
from gdk.aws_clients.Greengrassv2Client import Greengrassv2Client


TARGET_ARN_PATTERN = re.compile(
    r"^arn:(aws|aws-cn|aws-us-gov):iot:[a-z0-9-]+:[0-9]+:(thing|thinggroup)/.+$"
)


class ComponentDeployConfiguration(GDKProject):
    """Configuration handler for the deploy command."""

    def __init__(self, args: dict) -> None:
        super().__init__()
        self._args = args
        self._deploy_config = self.component_config.get("deploy", {})
        self._publish_config = self.component_config.get("publish", {})

        self.region = self._get_region()
        self.account_num = self._get_account_number()
        self.target_arn = self._get_target_arn()
        self.deployment_name = self._get_deployment_name()
        self.component_version = self._get_component_version()
        self.deployment_policies = self._get_deployment_policies()

    def _get_region(self) -> str:
        """Get region from publish config (reuse publish region)."""
        region = self._publish_config.get("region", "")
        if not region:
            raise ValueError("Region not configured. Please set region in publish configuration.")
        return region

    def _get_account_number(self) -> str:
        """Get AWS account number using STS."""
        try:
            sts_client = boto3.client("sts")
            account_num = sts_client.get_caller_identity().get("Account")
            logging.debug("Identified account number as '%s'.", account_num)
            return account_num
        except Exception:
            logging.error("Error while fetching account number from credentials.")
            raise

    def _get_target_arn(self) -> str:
        """Get target ARN from CLI args or config, validate format."""
        target_arn = self._args.get("target_arn")
        if not target_arn:
            target_arn = self._deploy_config.get("target_arn")

        if not target_arn:
            raise ValueError(
                "Target ARN is required. Provide --target-arn or set deploy.target_arn in gdk-config.json"
            )

        if not self._validate_target_arn_format(target_arn):
            raise ValueError(
                f"Invalid target ARN format: {target_arn}. Expected IoT thing or thing group ARN."
            )

        return target_arn

    def _get_deployment_name(self) -> Optional[str]:
        """Get optional deployment name from CLI args or config."""
        deployment_name = self._args.get("deployment_name")
        if not deployment_name:
            deployment_name = self._deploy_config.get("deployment_name")
        return deployment_name

    def _get_component_version(self) -> str:
        """Get component version, resolving NEXT_PATCH if needed."""
        version = self._args.get("component_version")
        if not version:
            version = self.component_config.get("version")

        if not version:
            raise ValueError("Component version is required.")

        if version == "NEXT_PATCH":
            logging.debug("Resolving NEXT_PATCH to latest published version.")
            return self._resolve_latest_version()

        return version

    def _resolve_latest_version(self) -> str:
        """Resolve the latest published version of the component."""
        try:
            component_arn = self._get_component_arn()
            client = Greengrassv2Client(self.region)
            latest_version = client.get_highest_cloud_component_version(component_arn)
            if not latest_version:
                raise ValueError(
                    f"No published version found for component '{self.component_name}'. "
                    "Run 'gdk component publish' first."
                )
            logging.info("Resolved latest version: %s", latest_version)
            return latest_version
        except Exception as e:
            logging.error("Failed to resolve latest component version: %s", e)
            raise

    def _get_component_arn(self) -> str:
        """Construct the component ARN."""
        partition = self._get_aws_partition()
        return f"arn:{partition}:greengrass:{self.region}:{self.account_num}:components:{self.component_name}"

    def _get_aws_partition(self) -> str:
        """Get AWS partition for the region."""
        session = boto3.Session()
        return session.get_partition_for_region(region_name=self.region)

    def _get_deployment_policies(self) -> Optional[dict]:
        """Get deployment policies from config if present."""
        policies = self._deploy_config.get("deployment_policies")
        if not policies:
            return None

        api_policies = {}

        if "failure_handling_policy" in policies:
            api_policies["failureHandlingPolicy"] = policies["failure_handling_policy"]

        if "component_update_policy" in policies:
            update_policy = policies["component_update_policy"]
            api_update_policy = {}
            if "timeout_in_seconds" in update_policy:
                api_update_policy["timeoutInSeconds"] = update_policy["timeout_in_seconds"]
            if "action" in update_policy:
                api_update_policy["action"] = update_policy["action"]
            if api_update_policy:
                api_policies["componentUpdatePolicy"] = api_update_policy

        return api_policies if api_policies else None

    def _validate_target_arn_format(self, arn: str) -> bool:
        """Validate ARN matches IoT thing or thing group pattern."""
        return bool(TARGET_ARN_PATTERN.match(arn))
