from collections.abc import Awaitable, Callable
from datetime import datetime
from enum import Enum
from typing import Literal

from mcp.types import TextContent, Tool
from pydantic import BaseModel, Field


class Quota(BaseModel):
    id: str | None = None
    name: str | None = None
    maximum: int | None = None
    current: int | None = None
    unit: str | None = None

class InstanceTypeQuota(BaseModel):
    on_demand: Quota | None = Field(None, alias="onDemand")
    spot: Quota | None = None
    reserved: Quota | None = None

    class Config:
        populate_by_name = True

class InstanceTypePrice(BaseModel):
    instance_type_price_id: str | None = Field(None, alias="instanceTypePriceId")
    operating_system: str | None = Field(None, alias="operatingSystem")
    instance_type: str | None = Field(None, alias="instanceType")
    term_type: str | None = Field(None, alias="termType")
    term_attributes: dict[str, str] | None = Field(None, alias="termAttributes")
    unit: str | None = None
    price_usd: str | None = Field(None, alias="priceUsd")
    usage_type: str | None = Field(None, alias="usageType")

    class Config:
        populate_by_name = True

class CurrencyAmount(BaseModel):
    currency: str | None = None
    amount: str | None = None

class Storage(BaseModel):
    count: int | None = None
    size: str | None = None
    type: str | None = None
    min_size: str | None = Field(None, alias="minSize")
    max_size: str | None = Field(None, alias="maxSize")
    price_per_gb_hr: CurrencyAmount | None = Field(None, alias="pricePerGbHr")

    class Config:
        populate_by_name = True

class Gpu(BaseModel):
    count: int | None = None
    memory: str | None = None
    manufacturer: str | None = None
    name: str | None = None
    network_details: str | None = Field(None, alias="networkDetails")
    memory_details: str | None = Field(None, alias="memoryDetails")

    class Config:
        populate_by_name = True

class WorkspaceGroupPlatform(str, Enum):
    NOOP = "noop"
    AWS = "aws"
    DEV_PLANE = "dev-plane"
    AWS_EC2_SPOT = "aws:ec2:spot"

class WorkspaceGroupStatus(str, Enum):
    DEPLOYING = "DEPLOYING"
    RUNNING = "RUNNING"
    DEPRECATED = "DEPRECATED"
    DELETING = "DELETING"
    FAILURE = "FAILURE"

class TenantType(str, Enum):
    SHARED = "shared"
    ISOLATED = "isolated"

class Metadata(BaseModel):
    created_at: datetime | None = Field(None, alias="createdAt")
    updated_at: datetime | None = Field(None, alias="updatedAt")
    deleted_at: datetime | None = Field(None, alias="deletedAt")
    id: str | None = None
    org_id: str | None = Field(None, alias="orgId")

    class Config:
        populate_by_name = True

class WorkspaceGroup(BaseModel):
    metadata: Metadata | None = None
    name: str | None = None
    host: str | None = None  # Assuming uri.Host is a string
    platform: WorkspaceGroupPlatform | None = None
    platform_id: str | None = Field(None, alias="platformId")
    platform_region: str | None = Field(None, alias="platformRegion")
    platform_type: str | None = Field(None, alias="platformType")
    usable_regions: list[str] | None = Field(None, alias="usableRegions")
    status: WorkspaceGroupStatus | None = None
    workspaces: list["Workspace"] | None = None
    tenant_type: TenantType | None = Field(None, alias="tenantType")
    version: str | None = None
    tags: dict[str, list[str]] | None = None

    class Config:
        populate_by_name = True

class Location(BaseModel):
    name: str | None = None
    description: str | None = None
    available: bool | None = None
    endpoint: str | None = None
    country: str | None = None

class WorkspaceGroupWithLocations(WorkspaceGroup):
    locations: list[Location] | None = None

class InstanceType(BaseModel):
    type: str | None = None
    supported_gpus: list[Gpu] | None = Field(None, alias="supportedGpus")
    supported_storage: list[Storage] | None = Field(None, alias="supportedStorage")
    memory: str | None = None
    maximum_network_interfaces: int | None = Field(None, alias="maximumNetworkInterfaces")
    network_performance: str | None = Field(None, alias="networkPerformance")
    supported_num_cores: list[int] | None = Field(None, alias="supportedNumCores")
    default_cores: int | None = Field(None, alias="defaultCores")
    vcpu: int | None = None
    supported_architectures: list[str] | None = Field(None, alias="supportedArchitectures")
    clock_speed_in_ghz: str | None = Field(None, alias="clockSpeedInGhz")
    sub_location: str | None = Field(None, alias="subLocation")
    prices: list[InstanceTypePrice] | None = None
    default_price: str | None = Field(None, alias="defaultPrice")
    elastic_root_volume: bool | None = Field(None, alias="elasticRootVolume")
    supported_usage_classes: list[str] | None = Field(None, alias="supportedUsageClasses")
    quota: InstanceTypeQuota | None = None
    location: str | None = None
    is_available: bool | None = Field(None, alias="isAvailable")
    variable_price: bool | None = Field(None, alias="variablePrice")
    rebootable: bool | None = None
    preemptible: bool | None = None
    base_price: CurrencyAmount | None = Field(None, alias="basePrice")
    sub_location_type_changeable: bool | None = Field(None, alias="subLocationTypeChangeable")
    estimated_deploy_time: str | None = Field(None, alias="estimatedDeployTime")
    user_privilege_escalation_disabled: bool | None = Field(None, alias="userPrivilegeEscalationDisabled")
    not_privileged: bool | None = Field(None, alias="notPrivileged")
    is_container: bool | None = Field(None, alias="isContainer")

    class Config:
        populate_by_name = True

class InstanceTypeWorkspaceGroup(InstanceType):
    workspace_groups: list[WorkspaceGroup] | None = Field(None, alias="workspaceGroups")

    class Config:
        populate_by_name = True


class WorkspaceGroupError(BaseModel):
    workspace_group: WorkspaceGroup | None = Field(None, alias="workspaceGroup")
    error_message: str | None = Field(None, alias="errorMessage")

    class Config:
        populate_by_name = True


class AllInstanceTypeObj(BaseModel):
    all_instance_types: list[InstanceTypeWorkspaceGroup] | None = Field(None, alias="allInstanceTypes")
    workspace_group_errors: list[WorkspaceGroupError] | None = Field(None, alias="workspaceGroupErrors")

    class Config:
        populate_by_name = True

Workspace_Group_Ids: dict[str, str] = {
    "aws": "devplane-brev-1",
    "gcp": "GCP",
    "azure": "azure-dgxc-wg",
    "crusoe": "crusoe-brev-wg",
    "lambda-labs": "lambda-labs-test",
    "fluidstack": "FluidStack",
    "launchpad": "launchpad-test-wg",
    "akash": "akash-brev-wg",
    "gcpalpha": "dgxc-gcp",
}

class CloudProvider(str, Enum):
    AWS = "aws"
    GCP = "gcp"
    AZURE = "azure"
    CRUSOE = "crusoe"
    LAMBDA_LABS = "lambda-labs"
    FLUIDSTACK = "fluidstack"
    LAUNCHPAD = "launchpad"
    AKASH = "akash"
    GCPALPHA = "gcpalpha"


    def get_workspace_group_id(self):
        return Workspace_Group_Ids[self.value]

DEFAULT_VERB_CONFIG = """\
build:
  system_packages: []
  python_version: '3.10'
  cuda: 12.0.1
  python_packages:
    - jupyterlab
  run:
    - sh -c "$(curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh)" "" --unattended
user:
  shell: zsh
  authorized_keys_path: /home/ubuntu/.ssh/authorized_keys
ports:
  - '2222:22'
services:
  - name: jupyter
    entrypoint: jupyter-lab --ip=0.0.0.0 --no-browser --NotebookApp.token='' --NotebookApp.password=''
    ports:
      - '8888'"""

class CreateWorkspaceRequest(BaseModel):
    # version: Optional[str] = None
    name: str
    # description: Optional[str] = None
    workspace_group_id: str | None = Field(None, alias="workspaceGroupId")
    # workspace_template_id: Optional[str] = Field(None, alias="workspaceTemplateId")
    # workspace_class: Optional[WorkspaceClassID] = Field(None, alias="workspaceClassId")
    # git_repo: Optional[str] = Field(None, alias="gitRepo")
    # is_stoppable: Optional[bool] = Field(None, alias="isStoppable")
    # tunnel: Optional[WorkspaceTunnel] = None
    # primary_application_id: Optional[str] = Field(None, alias="primaryApplicationId")
    # startup_script: Optional[str] = Field(None, alias="startupScript")
    # startup_script_path: Optional[str] = Field(None, alias="startupScriptPath")
    # ide_config: Optional[ClientConfig] = Field(None, alias="ideConfig")
    # dont_check_ssh_keys: bool = Field(False, alias="dontCheckSSHKeys")
    # repos: ReposV0
    # execs: ExecsV0
    # init_branch: Optional[str] = Field(None, alias="initBranch")
    # dot_brev_path: Optional[str] = Field(None, alias="dotBrevPath")
    # repos_v1: Optional[ReposV1] = Field(None, alias="reposV1")
    # execs_v1: Optional[ExecsV1] = Field(None, alias="execsV1")
    instance_type: str | None = Field(None, alias="instanceType")
    # disk_storage: Optional[str] = Field(None, alias="diskStorage")
    # region: Optional[str] = None
    # image: Optional[str] = None
    # architecture: Optional[Architecture] = None
    # spot: bool = False
    # on_container: bool = Field(False, alias="onContainer")
    # initial_container_image: Optional[str] = Field(None, alias="containerImage")
    verb_yaml: str | None = Field(DEFAULT_VERB_CONFIG, alias="verbYaml")
    # base_image: Optional[str] = Field(None, alias="baseImage")
    # custom_container: Optional[CustomContainer] = Field(None, alias="customContainer")
    # port_mappings: Optional[Dict[str, str]] = Field(None, alias="portMappings")
    workspace_version: Literal["v1", "v0"] | None = Field("v1", alias="workspaceVersion")
    # retry_for: Optional[str] = Field(None, alias="retryFor")
    # vm_only_mode: bool = Field(False, alias="vmOnlyMode")
    # files: Optional[List[FileRequest]] = None
    # labels: Optional[Dict[str, str]] = None
    # launch_jupyter_on_start: bool = Field(False, alias="launchJupyterOnStart")

    class Config:
        populate_by_name = True

class WorkspaceStatus(str, Enum):
    DEPLOYING = "DEPLOYING"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    STOPPING = "STOPPING"
    STOPPED = "STOPPED"
    DELETING = "DELETING"
    FAILURE = "FAILURE"

class HealthStatus(str, Enum):
    UNSPECIFIED = ""
    HEALTHY = "HEALTHY"
    UNHEALTHY = "UNHEALTHY"
    UNAVAILABLE = "UNAVAILABLE"

class ServiceType(str, Enum):
    SSH = "SSH"
    HTTP = "HTTP"
    HTTPS = "HTTPS"
    TCP = "TCP"
    RDP = "RDP"

class WorkspaceCapability(str, Enum):
    STOP_START_INSTANCE = "stop-start-instance"
    AUTOSTOP = "autostop"
    EXPOSE_PUBLIC_PORTS = "expose-public-ports"
    CLONE = "clone"
    RETIRE_VOLUME = "retire-volume"
    MACHINE_IMAGE = "machine-image"
    MODIFY_FIREWALL = "modify-firewall"
    INSTANCE_USER_DATA = "instance-userdata"
    VPC_SUBNETS = "vpc-subnets"
    CONTAINER_CLOUD = "container-cloud"


class VerbBuildStatus(str, Enum):
    UNSPECIFIED = ""
    CREATE_FAILED = "CREATE_FAILED"
    PENDING = "PENDING"
    BUILDING = "BUILDING"
    COMPLETED = "COMPLETED"

class FileType(str, Enum):
    COLAB = "colab"
    NOTEBOOK = "notebook"
    GITHUB = "github"
    GITLAB = "gitlab"

class WorkspaceStartStatus(str, Enum):
    UNSPECIFIED = ""
    STARTING = "STARTING"
    FAILURE = "FAILURE"
    STARTED = "STARTED"

class WorkspaceVersion(str, Enum):
    UNSPECIFIED = ""
    V0 = "v0"
    V1 = "v1"

class WorkspaceApplicationAPIKey(BaseModel):
    enabled: bool
    id: str
    client_id: str = Field(alias="clientID")
    client_secret: str = Field(alias="clientSecret")

class WorkspaceApplicationPolicy(BaseModel):
    allowed_user_auth_ids: list[str] = Field(alias="allowedUserAuthIDs")
    allow_everyone: bool = Field(alias="allowEveryone")
    api_key: WorkspaceApplicationAPIKey = Field(alias="apiKey")
    allowed_user_provider_ids: list[str] = Field(alias="allowedUserProviderIDs")

class WorkspaceApplication(BaseModel):
    cloudflare_application_id: str = Field(alias="cloudflareApplicationID")
    cloudflare_dns_record_id: str = Field(alias="cloudflareDnsRecordID")
    hostname: str
    name: str
    service_type: ServiceType = Field(alias="serviceType")
    port: int
    application_setup_bash: str = Field(alias="userApplicationSetupBash")
    policy: WorkspaceApplicationPolicy
    health_check_id: str = Field(alias="healthCheckID")

class WorkspaceTunnel(BaseModel):
    tunnel_id: str = Field(alias="tunnelID")
    applications: list[WorkspaceApplication]
    tunnel_setup_bash: str = Field(alias="tunnelSetupBash")
    tunnel_status: HealthStatus = Field(alias="tunnelStatus")

class Thresholds(BaseModel):
    failure_threshold: int = Field(alias="failureThreshold")
    success_threshold: int = Field(alias="successThreshold")

class Timestamp(BaseModel):
    seconds: int
    nanos: int

class HealthCheck(BaseModel):
    health_check_id: str = Field(alias="healthCheckId")
    create_time: Timestamp | None = Field(alias="createTime")
    update_time: Timestamp | None = Field(alias="updateTime")
    labels: dict[str, str]
    status: str
    thresholds: Thresholds | None = None

class FileMetadata(BaseModel):
    type: FileType

class FileObject(BaseModel):
    url: str
    path: str
    metadata: FileMetadata

class ClientConfig(BaseModel):
    model_config = {"extra": "allow"}

class ReposV1(BaseModel):
    model_config = {"extra": "allow"}

class ExecsV1(BaseModel):
    model_config = {"extra": "allow"}

class CustomContainer(BaseModel):
    model_config = {"extra": "allow"}

class WorkspaceTemplateJSON(BaseModel):
    model_config = {"extra": "allow"}

class Workspace(BaseModel):
    id: str
    workspace_group_id: str = Field(alias="workspaceGroupId")
    organization_id: str = Field(alias="organizationId")
    name: str
    description: str
    created_by_user_id: str = Field(alias="createdByUserId")
    dns: str | None = None
    password: str | None = None
    workspace_class: str = Field(alias="workspaceClassId")
    git_repo: str | None = Field(None, alias="gitRepo")
    workspace_template: WorkspaceTemplateJSON = Field(alias="workspaceTemplate")
    status: WorkspaceStatus
    status_message: str = Field(alias="statusMessage")
    health_status: HealthStatus = Field(alias="healthStatus")
    last_online_at: str = Field(alias="lastOnlineAt")
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")
    version: str
    ssh_port: int = Field(alias="sshPort")
    ssh_user: str = Field(alias="sshUser")
    ssh_proxy_hostname: str = Field(alias="sshProxyHostname")
    host_ssh_port: int = Field(alias="hostSshPort")
    host_ssh_user: str = Field(alias="hostSshUser")
    host_ssh_proxy_hostname: str = Field(alias="hostSshProxyHostname")
    on_container: bool = Field(alias="onContainer")
    is_stoppable: bool = Field(alias="isStoppable")
    tunnel: WorkspaceTunnel | None = None
    primary_application_id: str | None = Field(None, alias="primaryApplicationId")
    startup_script: str = Field(alias="startupScript")
    startup_script_path: str = Field(alias="startupScriptPath")
    init_branch: str = Field(alias="initBranch")
    dot_brev_path: str = Field(alias="dotBrevPath")
    network_id: str = Field(alias="networkId")
    ide_config: ClientConfig = Field(alias="ideConfig")
    # repos: ReposV0
    # execs: ExecsV0
    repos_v1: ReposV1 | None = Field(None, alias="reposV1")
    execs_v1: ExecsV1 | None = Field(None, alias="execsV1")
    stop_timeout: int | None = Field(None, alias="stopTimeout")
    instance_type: str = Field(alias="instanceType")
    disk_storage: str = Field(alias="diskStorage")
    image: str
    region: str
    exposed_ports: list[int] = Field(alias="exposedPorts")
    spot: bool
    workspace_capabilities: list[WorkspaceCapability] = Field(alias="workspaceCapabilities")
    workspace_image_uri: str = Field(alias="workspaceImageUri")
    verb_yaml: str | None = Field(None, alias="verbYaml")
    verb_build_status: VerbBuildStatus = Field(alias="verbBuildStatus")
    health_checks: list[HealthCheck] | None = Field(alias="healthCheck")
    file_objects: dict[str, FileObject] | None = Field(None, alias="fileObjects")
    additional_users: list[str] | None = Field(None, alias="additionalUsers")
    base_image: str | None = Field(None, alias="baseImage")
    port_mappings: dict[str, str] | None = Field(None, alias="portMappings")
    last_start_status: WorkspaceStartStatus = Field(alias="lastStartStatus")
    last_start_status_message: str = Field(alias="lastStartStatusMessage")
    workspace_version: WorkspaceVersion = Field(alias="workspaceVersion")
    vm_only_mode: bool = Field(alias="vmOnlyMode")
    custom_container: CustomContainer | None = Field(None, alias="customContainer")
    instance_type_info: InstanceType | None = Field(None, alias="instanceTypeInfo")

    class Config:
        populate_by_name = True

class CredentialsFile(BaseModel):
    access_token: str
    refresh_token: str

class ActiveOrgFile(BaseModel):
    id: str
    name: str
    user_network_id: str = Field(alias="userNetworkId")

class ToolModel(BaseModel):
    tool: Tool
    call_tool: Callable[..., Awaitable[list[TextContent]]]
