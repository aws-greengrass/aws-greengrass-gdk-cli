import logging
import boto3


class Greengrassv2Client:
    """
    Greengrasv2 client utils wrapper
    """

    def __init__(self, _region):
        self.client = boto3.client("greengrassv2", region_name=_region)

    def get_highest_cloud_component_version(self, component_arn) -> str:
        """
        Gets highest version of the component from the sorted order of its versions from an account in a region.

        Returns highest version of the component if it exists already. Else returns None.
        """

        try:
            component_versions = self.get_component_version(component_arn)
            if not component_versions:
                return None
            return component_versions[0]["componentVersion"]
        except Exception:
            logging.error("Error while getting the component versions using arn: %s.", component_arn)
            raise

    def get_component_version(self, component_arn) -> dict:
        comp_list_response = self.client.list_component_versions(arn=component_arn)
        return comp_list_response["componentVersions"]

    def create_gg_component(self, file_path) -> None:
        """
        Creates a GreengrassV2 private component version using its recipe.

        Raises an exception if the recipe is invalid or the request is not successful.
        """
        with open(file_path, "r", encoding="utf-8") as f:
            try:
                response = self.client.create_component_version(inlineRecipe=f.read())
                logging.info(
                    "Created private version '%s' of the component '%s' in the account.",
                    response.get("componentVersion"),
                    response.get("componentName"),
                )
            except Exception:
                logging.error("Failed to create a private version of the component using the recipe at '%s'.", file_path)
                raise

    def create_deployment(
        self,
        target_arn: str,
        component_name: str,
        component_version: str,
        deployment_name: str = None,
        deployment_policies: dict = None,
    ) -> dict:
        """
        Create a Greengrass deployment to the specified target.

        Returns CreateDeployment API response containing deploymentId.
        """
        params = {
            "targetArn": target_arn,
            "components": {
                component_name: {"componentVersion": component_version}
            },
        }

        if deployment_name:
            params["deploymentName"] = deployment_name

        if deployment_policies:
            params["deploymentPolicies"] = deployment_policies

        try:
            response = self.client.create_deployment(**params)
            logging.debug("CreateDeployment response: %s", response)
            return response
        except Exception:
            logging.error(
                "Failed to create deployment for component '%s' to target '%s'.",
                component_name,
                target_arn,
            )
            raise

    def component_version_exists(self, component_version_arn: str) -> bool:
        """
        Check if a specific component version exists in the account.
        """
        try:
            self.client.get_component(arn=component_version_arn)
            return True
        except self.client.exceptions.ResourceNotFoundException:
            return False
        except Exception:
            logging.error("Error checking component version: %s", component_version_arn)
            raise
