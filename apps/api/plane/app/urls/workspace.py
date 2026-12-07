# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

from django.urls import path


from plane.app.views import (
    ProjectFocusEndpoint,
    WorkspaceFocusEndpoint,
    UserWorkspaceInvitationsViewSet,
    WorkSpaceViewSet,
    WorkspaceJoinEndpoint,
    WorkSpaceMemberViewSet,
    WorkspaceInvitationsViewset,
    WorkspaceMemberUserEndpoint,
    WorkspaceMemberUserViewsEndpoint,
    WorkSpaceAvailabilityCheckEndpoint,
    UserLastProjectWithWorkspaceEndpoint,
    WorkspaceThemeViewSet,
    WorkspaceAdminMessageEndpoint,
    DepartmentListEndpoint,
    DepartmentMembersEndpoint,
    WorkspaceRaciNotificationsEndpoint,
    InitiativeDetailEndpoint,
    InitiativeEpicDetailEndpoint,
    InitiativeEpicSearchEndpoint,
    InitiativeEpicsEndpoint,
    InitiativeListEndpoint,
    InitiativeProjectDetailEndpoint,
    InitiativeProjectsEndpoint,
    InitiativeUpdatesEndpoint,
    UserGroupDetailEndpoint,
    UserGroupFilterableEndpoint,
    UserGroupListEndpoint,
    UserGroupMemberDetailEndpoint,
    UserGroupMembersEndpoint,
    WorkspaceUserProfileStatsEndpoint,
    WorkspaceUserActivityEndpoint,
    WorkspaceUserProfileEndpoint,
    WorkspaceUserProfileIssuesEndpoint,
    WorkspaceLabelsEndpoint,
    WorkspaceProjectMemberEndpoint,
    WorkspaceUserPropertiesEndpoint,
    WorkspaceStatesEndpoint,
    WorkspaceEstimatesEndpoint,
    ExportWorkspaceUserActivityEndpoint,
    WorkspaceModulesEndpoint,
    WorkspaceCyclesEndpoint,
    WorkspaceFavoriteEndpoint,
    WorkspaceFavoriteGroupEndpoint,
    WorkspaceDraftIssueViewSet,
    QuickLinkViewSet,
    UserRecentVisitViewSet,
    WorkspaceHomePreferenceViewSet,
    WorkspaceStickyViewSet,
    WorkspaceUserPreferenceViewSet,
    WorkspaceFeatureEndpoint,
    WorkspaceDefaultAppEndpoint,
    WorkspaceWorkItemTemplateViewSet,
    WorkspaceIssueTypeViewSet,
    WorkspaceIssueTypeCatalogueEndpoint,
    WorkspaceProjectTemplateViewSet,
)


urlpatterns = [
    path(
        "workspace-slug-check/",
        WorkSpaceAvailabilityCheckEndpoint.as_view(),
        name="workspace-availability",
    ),
    path(
        "workspaces/",
        WorkSpaceViewSet.as_view({"get": "list", "post": "create"}),
        name="workspace",
    ),
    path(
        "workspaces/<str:slug>/",
        WorkSpaceViewSet.as_view(
            {
                "get": "retrieve",
                "put": "update",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="workspace",
    ),
    path(
        "workspaces/<str:slug>/invitations/",
        WorkspaceInvitationsViewset.as_view({"get": "list", "post": "create"}),
        name="workspace-invitations",
    ),
    path(
        "workspaces/<str:slug>/invitations/<uuid:pk>/",
        WorkspaceInvitationsViewset.as_view({"delete": "destroy", "get": "retrieve", "patch": "partial_update"}),
        name="workspace-invitations",
    ),
    # user workspace invitations
    path(
        "users/me/workspaces/invitations/",
        UserWorkspaceInvitationsViewSet.as_view({"get": "list", "post": "create"}),
        name="user-workspace-invitations",
    ),
    path(
        "workspaces/<str:slug>/invitations/<uuid:pk>/join/",
        WorkspaceJoinEndpoint.as_view(),
        name="workspace-join",
    ),
    # user join workspace
    path(
        "workspaces/<str:slug>/members/",
        WorkSpaceMemberViewSet.as_view({"get": "list"}),
        name="workspace-member",
    ),
    path(
        "workspaces/<str:slug>/project-members/",
        WorkspaceProjectMemberEndpoint.as_view(),
        name="workspace-member-roles",
    ),
    path(
        "workspaces/<str:slug>/members/<uuid:pk>/",
        WorkSpaceMemberViewSet.as_view({"patch": "partial_update", "delete": "destroy", "get": "retrieve"}),
        name="workspace-member",
    ),
    path(
        "workspaces/<str:slug>/members/leave/",
        WorkSpaceMemberViewSet.as_view({"post": "leave"}),
        name="leave-workspace-members",
    ),
    path(
        "users/last-visited-workspace/",
        UserLastProjectWithWorkspaceEndpoint.as_view(),
        name="workspace-project-details",
    ),
    path(
        "workspaces/<str:slug>/workspace-members/me/",
        WorkspaceMemberUserEndpoint.as_view(),
        name="workspace-member-details",
    ),
    path(
        "workspaces/<str:slug>/workspace-views/",
        WorkspaceMemberUserViewsEndpoint.as_view(),
        name="workspace-member-views-details",
    ),
    path(
        "workspaces/<str:slug>/admin-messages/",
        WorkspaceAdminMessageEndpoint.as_view(),
        name="workspace-admin-messages",
    ),
    path(
        "workspaces/<str:slug>/workspace-themes/",
        WorkspaceThemeViewSet.as_view({"get": "list", "post": "create"}),
        name="workspace-themes",
    ),
    path(
        "workspaces/<str:slug>/workspace-themes/<uuid:pk>/",
        WorkspaceThemeViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        name="workspace-themes",
    ),
    path(
        "workspaces/<str:slug>/user-groups/",
        UserGroupListEndpoint.as_view(),
        name="workspace-user-groups",
    ),
    path(
        "workspaces/<str:slug>/departments/",
        DepartmentListEndpoint.as_view(),
        name="workspace-departments",
    ),
    path(
        "workspaces/<str:slug>/departments/members/",
        DepartmentMembersEndpoint.as_view(),
        name="workspace-department-members",
    ),
    path(
        "workspaces/<str:slug>/raci-notifications/",
        WorkspaceRaciNotificationsEndpoint.as_view(),
        name="workspace-raci-notifications",
    ),
    path(
        "workspaces/<str:slug>/user-groups/filterable/",
        UserGroupFilterableEndpoint.as_view(),
        name="workspace-user-groups-filterable",
    ),
    path(
        "workspaces/<str:slug>/user-groups/<uuid:pk>/",
        UserGroupDetailEndpoint.as_view(),
        name="workspace-user-group",
    ),
    path(
        "workspaces/<str:slug>/user-groups/<uuid:pk>/members/",
        UserGroupMembersEndpoint.as_view(),
        name="workspace-user-group-members",
    ),
    path(
        "workspaces/<str:slug>/user-groups/<uuid:pk>/members/<uuid:user_id>/",
        UserGroupMemberDetailEndpoint.as_view(),
        name="workspace-user-group-member",
    ),
    path(
        "workspaces/<str:slug>/focus/",
        WorkspaceFocusEndpoint.as_view(),
        name="workspace-focus",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/focus/",
        ProjectFocusEndpoint.as_view(),
        name="project-focus",
    ),
    path(
        "workspaces/<str:slug>/initiatives/",
        InitiativeListEndpoint.as_view(),
        name="workspace-initiatives",
    ),
    path(
        "workspaces/<str:slug>/initiatives/<uuid:pk>/",
        InitiativeDetailEndpoint.as_view(),
        name="workspace-initiative",
    ),
    path(
        "workspaces/<str:slug>/initiatives/<uuid:pk>/projects/",
        InitiativeProjectsEndpoint.as_view(),
        name="workspace-initiative-projects",
    ),
    path(
        "workspaces/<str:slug>/initiatives/<uuid:pk>/projects/<uuid:project_id>/",
        InitiativeProjectDetailEndpoint.as_view(),
        name="workspace-initiative-project",
    ),
    path(
        "workspaces/<str:slug>/initiatives/<uuid:pk>/epics/",
        InitiativeEpicsEndpoint.as_view(),
        name="workspace-initiative-epics",
    ),
    path(
        "workspaces/<str:slug>/initiatives/<uuid:pk>/epics/search/",
        InitiativeEpicSearchEndpoint.as_view(),
        name="workspace-initiative-epic-search",
    ),
    path(
        "workspaces/<str:slug>/initiatives/<uuid:pk>/epics/<uuid:epic_id>/",
        InitiativeEpicDetailEndpoint.as_view(),
        name="workspace-initiative-epic",
    ),
    path(
        "workspaces/<str:slug>/initiatives/<uuid:pk>/updates/",
        InitiativeUpdatesEndpoint.as_view(),
        name="workspace-initiative-updates",
    ),
    path(
        "workspaces/<str:slug>/user-stats/<uuid:user_id>/",
        WorkspaceUserProfileStatsEndpoint.as_view(),
        name="workspace-user-stats",
    ),
    path(
        "workspaces/<str:slug>/user-activity/<uuid:user_id>/",
        WorkspaceUserActivityEndpoint.as_view(),
        name="workspace-user-activity",
    ),
    path(
        "workspaces/<str:slug>/user-activity/<uuid:user_id>/export/",
        ExportWorkspaceUserActivityEndpoint.as_view(),
        name="export-workspace-user-activity",
    ),
    path(
        "workspaces/<str:slug>/user-profile/<uuid:user_id>/",
        WorkspaceUserProfileEndpoint.as_view(),
        name="workspace-user-profile-page",
    ),
    path(
        "workspaces/<str:slug>/user-issues/<uuid:user_id>/",
        WorkspaceUserProfileIssuesEndpoint.as_view(),
        name="workspace-user-profile-issues",
    ),
    path(
        "workspaces/<str:slug>/labels/",
        WorkspaceLabelsEndpoint.as_view(),
        name="workspace-labels",
    ),
    path(
        "workspaces/<str:slug>/user-properties/",
        WorkspaceUserPropertiesEndpoint.as_view(),
        name="workspace-user-filters",
    ),
    path(
        "workspaces/<str:slug>/states/",
        WorkspaceStatesEndpoint.as_view(),
        name="workspace-state",
    ),
    path(
        "workspaces/<str:slug>/estimates/",
        WorkspaceEstimatesEndpoint.as_view(),
        name="workspace-estimate",
    ),
    path(
        "workspaces/<str:slug>/modules/",
        WorkspaceModulesEndpoint.as_view(),
        name="workspace-modules",
    ),
    path(
        "workspaces/<str:slug>/cycles/",
        WorkspaceCyclesEndpoint.as_view(),
        name="workspace-cycles",
    ),
    path(
        "workspaces/<str:slug>/user-favorites/",
        WorkspaceFavoriteEndpoint.as_view(),
        name="workspace-user-favorites",
    ),
    path(
        "workspaces/<str:slug>/user-favorites/<uuid:favorite_id>/",
        WorkspaceFavoriteEndpoint.as_view(),
        name="workspace-user-favorites",
    ),
    path(
        "workspaces/<str:slug>/user-favorites/<uuid:favorite_id>/group/",
        WorkspaceFavoriteGroupEndpoint.as_view(),
        name="workspace-user-favorites-groups",
    ),
    path(
        "workspaces/<str:slug>/draft-issues/",
        WorkspaceDraftIssueViewSet.as_view({"get": "list", "post": "create"}),
        name="workspace-draft-issues",
    ),
    path(
        "workspaces/<str:slug>/draft-issues/<uuid:pk>/",
        WorkspaceDraftIssueViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        name="workspace-drafts-issues",
    ),
    path(
        "workspaces/<str:slug>/draft-to-issue/<uuid:draft_id>/",
        WorkspaceDraftIssueViewSet.as_view({"post": "create_draft_to_issue"}),
        name="workspace-drafts-issues",
    ),
    # quick link
    path(
        "workspaces/<str:slug>/quick-links/",
        QuickLinkViewSet.as_view({"get": "list", "post": "create"}),
        name="workspace-quick-links",
    ),
    path(
        "workspaces/<str:slug>/quick-links/<uuid:pk>/",
        QuickLinkViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        name="workspace-quick-links",
    ),
    # Widgets
    path(
        "workspaces/<str:slug>/home-preferences/",
        WorkspaceHomePreferenceViewSet.as_view(),
        name="workspace-home-preference",
    ),
    path(
        "workspaces/<str:slug>/home-preferences/<str:key>/",
        WorkspaceHomePreferenceViewSet.as_view(),
        name="workspace-home-preference",
    ),
    path(
        "workspaces/<str:slug>/recent-visits/",
        UserRecentVisitViewSet.as_view({"get": "list"}),
        name="workspace-recent-visits",
    ),
    path(
        "workspaces/<str:slug>/stickies/",
        WorkspaceStickyViewSet.as_view({"get": "list", "post": "create"}),
        name="workspace-sticky",
    ),
    path(
        "workspaces/<str:slug>/stickies/<uuid:pk>/",
        WorkspaceStickyViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        name="workspace-sticky",
    ),
    path(
        "workspaces/<str:slug>/work-item-templates/",
        WorkspaceWorkItemTemplateViewSet.as_view({"get": "list", "post": "create"}),
        name="workspace-work-item-templates",
    ),
    path(
        "workspaces/<str:slug>/work-item-templates/<uuid:pk>/",
        WorkspaceWorkItemTemplateViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        name="workspace-work-item-templates-detail",
    ),
    path(
        "workspaces/<str:slug>/issue-types/",
        WorkspaceIssueTypeViewSet.as_view({"get": "list", "post": "create"}),
        name="workspace-issue-types",
    ),
    path(
        "workspaces/<str:slug>/issue-types/catalogue/",
        WorkspaceIssueTypeCatalogueEndpoint.as_view(),
        name="workspace-issue-type-catalogue",
    ),
    path(
        "workspaces/<str:slug>/issue-types/<uuid:pk>/",
        WorkspaceIssueTypeViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        name="workspace-issue-types-detail",
    ),
    path(
        "workspaces/<str:slug>/project-templates/",
        WorkspaceProjectTemplateViewSet.as_view({"get": "list", "post": "create"}),
        name="workspace-project-templates",
    ),
    path(
        "workspaces/<str:slug>/project-templates/<uuid:pk>/",
        WorkspaceProjectTemplateViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        name="workspace-project-templates-detail",
    ),
    # User Preference
    path(
        "workspaces/<str:slug>/sidebar-preferences/",
        WorkspaceUserPreferenceViewSet.as_view(),
        name="workspace-user-preference",
    ),
    # Feature switches
    path(
        "workspaces/<str:slug>/features/",
        WorkspaceFeatureEndpoint.as_view(),
        name="workspace-features",
    ),
    # Default app per role
    path(
        "workspaces/<str:slug>/default-apps/",
        WorkspaceDefaultAppEndpoint.as_view(),
        name="workspace-default-apps",
    ),
]
