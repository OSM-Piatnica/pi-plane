# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

from .project.base import (
    ProjectViewSet,
    ProjectIdentifierEndpoint,
    ProjectUserViewsEndpoint,
    ProjectFavoritesViewSet,
    DeployBoardViewSet,
    ProjectArchiveUnarchiveEndpoint,
)

from .project.access_request import (
    ProjectAccessRequestEndpoint,
    ProjectAccessRequestMineEndpoint,
    ProjectAccessRequestDetailEndpoint,
)

from .project.invite import (
    UserProjectInvitationsViewset,
    ProjectInvitationsViewset,
    ProjectJoinEndpoint,
)

from .project.member import (
    ProjectMemberViewSet,
    ProjectMemberUserEndpoint,
    UserProjectRolesEndpoint,
    ProjectMemberPreferenceEndpoint,
)

from .project.member_import import ProjectMemberImportEndpoint
from .project.member_export import ProjectMemberExportEndpoint
from .project.project_group import ProjectGroupDetailEndpoint, ProjectGroupEndpoint
from .project.duplicate import ProjectCopyRetryEndpoint, ProjectCopyStatusEndpoint, ProjectDuplicateEndpoint
from .project.issue_type import ProjectApprovalTypeEndpoint
from .project.issue_type import ProjectIssueTypeViewSet, ProjectIssueTypeBulkAssignEndpoint, ProjectEpicsEndpoint

from .user.instance_theme import UserInstanceThemeEndpoint
from .user.microsoft_todo import MicrosoftTodoConnectionEndpoint
from .user.base import (
    UserEndpoint,
    UpdateUserOnBoardedEndpoint,
    UpdateUserTourCompletedEndpoint,
    UserActivityEndpoint,
)


from .base import BaseAPIView, BaseViewSet

from .workspace.base import (
    WorkSpaceViewSet,
    UserWorkSpacesEndpoint,
    WorkSpaceAvailabilityCheckEndpoint,
    UserWorkspaceDashboardEndpoint,
    WorkspaceThemeViewSet,
    ExportWorkspaceUserActivityEndpoint,
)

from .workspace.draft import WorkspaceDraftIssueViewSet

from .workspace.home import WorkspaceHomePreferenceViewSet

from .workspace.favorite import (
    WorkspaceFavoriteEndpoint,
    WorkspaceFavoriteGroupEndpoint,
)
from .workspace.recent_visit import UserRecentVisitViewSet
from .workspace.user_preference import WorkspaceUserPreferenceViewSet
from .workspace.feature import WorkspaceFeatureEndpoint
from .workspace.default_app import WorkspaceDefaultAppEndpoint

from .workspace.member import (
    WorkSpaceMemberViewSet,
    WorkspaceMemberUserEndpoint,
    WorkspaceProjectMemberEndpoint,
    WorkspaceMemberUserViewsEndpoint,
)
from .workspace.invite import (
    WorkspaceInvitationsViewset,
    WorkspaceJoinEndpoint,
    UserWorkspaceInvitationsViewSet,
)
from .workspace.label import WorkspaceLabelsEndpoint
from .workspace.admin_message import WorkspaceAdminMessageEndpoint
from .workspace.raci_notifications import WorkspaceRaciNotificationsEndpoint
from .workspace.user_group import (
    DepartmentListEndpoint,
    DepartmentMembersEndpoint,
    UserGroupDetailEndpoint,
    UserGroupFilterableEndpoint,
    UserGroupListEndpoint,
    UserGroupMemberDetailEndpoint,
    UserGroupMembersEndpoint,
)
from .workspace.approval import WorkspaceApprovalListEndpoint
from .workspace.focus import ProjectFocusEndpoint, WorkspaceFocusEndpoint
from .workspace.initiative import (
    InitiativeDetailEndpoint,
    InitiativeEpicDetailEndpoint,
    InitiativeEpicSearchEndpoint,
    InitiativeEpicsEndpoint,
    InitiativeListEndpoint,
    InitiativeProjectDetailEndpoint,
    InitiativeProjectsEndpoint,
    InitiativeUpdatesEndpoint,
)
from .workspace.state import WorkspaceStatesEndpoint
from .workspace.user import (
    UserLastProjectWithWorkspaceEndpoint,
    WorkspaceUserProfileIssuesEndpoint,
    WorkspaceUserPropertiesEndpoint,
    WorkspaceUserProfileEndpoint,
    WorkspaceUserActivityEndpoint,
    WorkspaceUserProfileStatsEndpoint,
    UserActivityGraphEndpoint,
    UserIssueCompletedGraphEndpoint,
)
from .workspace.estimate import WorkspaceEstimatesEndpoint
from .workspace.module import WorkspaceModulesEndpoint
from .workspace.cycle import WorkspaceCyclesEndpoint
from .workspace.quick_link import QuickLinkViewSet
from .workspace.sticky import WorkspaceStickyViewSet
from .workspace.work_item_template import WorkspaceWorkItemTemplateViewSet
from .workspace.issue_type import WorkspaceIssueTypeViewSet
from .workspace.issue_type_catalogue import WorkspaceIssueTypeCatalogueEndpoint
from .workspace.project_template import WorkspaceProjectTemplateViewSet
from .workspace.project_issue_type_seed import WorkspaceProjectIssueTypeSeedEndpoint
from .workspace.project_template_groups import WorkspaceProjectTemplateGroupsEndpoint

from .state.base import StateViewSet, IntakeStateEndpoint
from .view.base import (
    WorkspaceViewViewSet,
    WorkspaceViewIssuesViewSet,
    IssueViewViewSet,
    IssueViewFavoriteViewSet,
)
from .cycle.base import (
    CycleViewSet,
    CycleDateCheckEndpoint,
    CycleFavoriteViewSet,
    TransferCycleIssueEndpoint,
    CycleUserPropertiesEndpoint,
    CycleAnalyticsEndpoint,
    CycleProgressEndpoint,
)
from .cycle.issue import CycleIssueViewSet
from .cycle.archive import CycleArchiveUnarchiveEndpoint

from .asset.base import FileAssetEndpoint, UserAssetsEndpoint, FileAssetViewSet
from .asset.v2 import (
    WorkspaceFileAssetEndpoint,
    UserAssetsV2Endpoint,
    StaticFileAssetEndpoint,
    AssetRestoreEndpoint,
    ProjectAssetEndpoint,
    ProjectBulkAssetEndpoint,
    AssetCheckEndpoint,
    DuplicateAssetEndpoint,
    WorkspaceAssetDownloadEndpoint,
    ProjectAssetDownloadEndpoint,
)
from .issue.base import (
    IssueListEndpoint,
    IssueViewSet,
    ProjectUserDisplayPropertyEndpoint,
    BulkDeleteIssuesEndpoint,
    DeletedIssuesListViewSet,
    IssuePaginatedViewSet,
    IssueDetailEndpoint,
    IssueBulkUpdateDateEndpoint,
    IssueMetaEndpoint,
    IssueDetailIdentifierEndpoint,
)

from .issue.activity import IssueActivityEndpoint
from .issue.hierarchy import IssueDateRollupEndpoint
from .issue.schedule import ProjectScheduleAnalysisEndpoint
from .project.baseline import (
    ProjectBaselineDetailEndpoint,
    ProjectBaselinesEndpoint,
    ProjectBaselineVarianceEndpoint,
)
from .issue.worklog import IssueWorkLogDetailEndpoint, IssueWorkLogsEndpoint
from .issue.raci import IssueRaciEndpoint, IssueRaciNotificationPreviewEndpoint, ProjectRaciWarningsEndpoint
from .issue.approval import (
    ApprovalCorrectionsEndpoint,
    ApprovalEndpoint,
    ApprovalEventsEndpoint,
    ApprovalStepApproveEndpoint,
    ApprovalVersionEndpoint,
    ApprovalWorkflowEndpoint,
)
from .issue.approval_delegation import (
    ApprovalApproverSuggestionsEndpoint,
    ApprovalStepDelegateEndpoint,
    ApprovalStepDelegatesEndpoint,
)
from .issue.approval_reasons import (
    ApprovalCorrectionAnswersEndpoint,
    ApprovalVersionDeleteEndpoint,
    ApprovalVersionWithdrawEndpoint,
)
from .document.base import (
    DocumentAdoptEndpoint,
    DocumentEndpoint,
    DocumentThumbnailEndpoint,
    DocumentUploadEndpoint,
    DocumentUploadFinishEndpoint,
    DocumentVersionDownloadEndpoint,
    DocumentVersionEndpoint,
)
from .document.annotation import DocumentAnnotationEndpoint, DocumentAnnotationResolveEndpoint
from .document.library import (
    DocumentLibraryDefaultEndpoint,
    DocumentLibraryEndpoint,
    DocumentLibrarySiteEndpoint,
    ProjectDocumentFolderEndpoint,
    ProjectDocumentSettingsEndpoint,
)

from .issue.archive import IssueArchiveViewSet, BulkArchiveIssuesEndpoint

from .issue.attachment import (
    IssueAttachmentEndpoint,
    # V2
    IssueAttachmentV2Endpoint,
)

from .issue.document_attachment import (
    IssueDocumentAttachmentBrowseEndpoint,
    IssueDocumentAttachmentEndpoint,
    IssueDocumentAttachmentLinkEndpoint,
    IssueDocumentAttachmentTargetEndpoint,
)

from .issue.comment import IssueCommentViewSet, CommentReactionViewSet

from .issue.label import LabelViewSet, BulkCreateIssueLabelsEndpoint

from .issue.link import IssueLinkViewSet

from .issue.relation import IssueRelationViewSet

from .issue.reaction import IssueReactionViewSet

from .issue.sub_issue import SubIssuesEndpoint

from .issue.subscriber import IssueSubscriberViewSet

from .issue.version import IssueVersionEndpoint, WorkItemDescriptionVersionEndpoint

from .issue.property_value import (
    IssuePropertyValueEndpoint,
    ProjectIssueTypePropertiesEndpoint,
    ProjectProcedureReferencesEndpoint,
)

from .module.base import (
    ModuleViewSet,
    ModuleLinkViewSet,
    ModuleFavoriteViewSet,
    ModuleUserPropertiesEndpoint,
)

from .module.issue import ModuleIssueViewSet

from .module.archive import ModuleArchiveUnarchiveEndpoint

from .api import ApiTokenEndpoint

from .page.base import (
    PageViewSet,
    PageFavoriteViewSet,
    PagesDescriptionViewSet,
    PageDuplicateEndpoint,
)
from .page.version import PageVersionEndpoint
from .page.live import PageLiveAccessEndpoint
from .page.wiki import (
    WikiPageAccessEndpoint,
    WikiPageArchiveEndpoint,
    WikiPageDescriptionEndpoint,
    WikiPageDetailEndpoint,
    WikiPageListEndpoint,
    WikiPageLockEndpoint,
    WikiPageVersionEndpoint,
    WikiProjectPagesEndpoint,
)

from .search.base import GlobalSearchEndpoint, SearchEndpoint
from .search.issue import IssueSearchEndpoint


from .external.base import (
    GPTIntegrationEndpoint,
    UnsplashEndpoint,
    WorkspaceGPTIntegrationEndpoint,
)
from .estimate.base import (
    ProjectEstimatePointEndpoint,
    BulkEstimatePointEndpoint,
    EstimatePointEndpoint,
)

from .intake.base import (
    IntakeViewSet,
    IntakeIssueViewSet,
    IntakeWorkItemDescriptionVersionEndpoint,
)

from .analytic.base import (
    AnalyticsEndpoint,
    AnalyticViewViewset,
    SavedAnalyticEndpoint,
    ExportAnalyticsEndpoint,
    DefaultAnalyticsEndpoint,
    ProjectStatsEndpoint,
)

from .analytic.advance import (
    AdvanceAnalyticsEndpoint,
    AdvanceAnalyticsStatsEndpoint,
    AdvanceAnalyticsChartEndpoint,
)

from .analytic.project_analytics import (
    ProjectAdvanceAnalyticsEndpoint,
    ProjectAdvanceAnalyticsStatsEndpoint,
    ProjectAdvanceAnalyticsChartEndpoint,
)

from .notification.base import (
    NotificationViewSet,
    UnreadNotificationEndpoint,
    UserNotificationPreferenceEndpoint,
)

from .exporter.base import ExportIssuesEndpoint
from .importer.work_items import ImportWorkItemsEndpoint


from .webhook.base import (
    WebhookEndpoint,
    WebhookLogsEndpoint,
    WebhookSecretRegenerateEndpoint,
)

from .error_404 import custom_404_view

from .notification.base import MarkAllReadNotificationViewSet
from .user.base import AccountEndpoint, ProfileEndpoint, UserSessionEndpoint

from .timezone.base import TimezoneEndpoint

from .workflow import (
    IssueWorkflowStatusEndpoint,
    IssueWorkflowTransitionEndpoint,
    ProjectWorkflowEnableEndpoint,
    ProjectWorkflowStatesEndpoint,
    WorkflowApprovalActionEndpoint,
    WorkflowBulkConfigEndpoint,
    WorkflowHistoryEndpoint,
    WorkflowViewSet,
)
