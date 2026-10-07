# Capability groups

Capability groups are flat, workspace-scoped sets used to bound discovery. Membership does not grant authorization.

Public operations:

- `GET /v1/capability-groups`
- `POST /v1/capability-groups`
- `GET /v1/capability-groups/{group_id}`
- `PUT /v1/capability-groups/{group_id}`
- `DELETE /v1/capability-groups/{group_id}`

Every member must already exist in the same workspace. Groups cannot contain groups. Deleting a group never deletes its capabilities.

