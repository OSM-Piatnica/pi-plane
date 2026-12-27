<br /><br />

<p align="center">
<a href="https://github.com/OSM-Piatnica/pi-plane">
  <img src="docs/assets/pi-plane-banner.png" alt="Pi-Plane Logo" width="400">
</a>
</p>
<p align="center"><b>Pi-Plane, the OSM Piątnica fork of Plane</b></p>

<p align="center">
    <a href="https://github.com/OSM-Piatnica/pi-plane"><b>Repository</b></a> •
    <a href="https://github.com/OSM-Piatnica/pi-plane/issues"><b>Issues</b></a> •
    <a href="docs/user-guide.md"><b>User guide</b></a> •
    <a href="https://github.com/OSM-Piatnica/pi-plane/blob/preview/CONTRIBUTING.md"><b>Contributing</b></a> •
    <a href="https://docs.plane.so/"><b>Upstream documentation</b></a>
</p>

> [!IMPORTANT]
> **Pi-Plane (Piątnica Fork of Plane) — Work in Progress**
>
> This is an internal modified version of Plane, forked by Okręgowa Spółdzielnia Mleczarska w Piątnicy (OSM Piątnica) and tailored to our organization's needs. The project is currently under active development. It may contain experimental features or configurations specific to our environment. Feel free to explore and use it at your own risk.
>
> **Original software:**  
> Copyright (c) 2023-present Plane Software, Inc. and contributors
>
> **Modifications:**  
> Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
>
> **File notices:**  
> Files created by Okręgowa Spółdzielnia Mleczarska w Piątnicy carry only our copyright line. Upstream files we changed keep the Plane Software notice and add a "Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy" line. Files that cannot hold comments, such as JSON locale files, carry no per-file notice; in them, Okręgowa Spółdzielnia Mleczarska w Piątnicy claims copyright only in the keys and translations it added or changed, and the rest remains under the original copyright holders' notices.
>
> All of the above is licensed under AGPL-3.0-only; see [LICENSE.txt](LICENSE.txt).

Pi-Plane is based on [Plane](https://github.com/makeplane/plane), an open-source project management tool to track issues, run ~sprints~ cycles, and manage product roadmaps without the chaos of managing the tool itself. 🧘‍♀️

## 🚀 Installation

Pi-Plane is meant to be self-hosted. For Docker Compose and Docker Swarm, follow the [Pi-Plane self-hosting guide](deployments/cli/community/README.md); for Kubernetes use the [Helm chart](deployments/helm/pi-plane/README.md). The upstream [deployment guides](https://developers.plane.so/self-hosting/overview) cover other methods, but they describe upstream Plane and may not match this fork.

| Installation methods | Docs link                                                                                                                                                                |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Docker               | [![Docker](https://img.shields.io/badge/docker-%230db7ed.svg?style=for-the-badge&logo=docker&logoColor=white)](deployments/cli/community/README.md)                      |
| Docker Swarm         | [![Docker](https://img.shields.io/badge/docker%20swarm-%230db7ed.svg?style=for-the-badge&logo=docker&logoColor=white)](deployments/cli/community/README.md#docker-swarm) |
| All-in-one image     | [![Docker](https://img.shields.io/badge/all--in--one-%230db7ed.svg?style=for-the-badge&logo=docker&logoColor=white)](deployments/aio/community/README.md)                |
| Kubernetes           | [![Kubernetes](https://img.shields.io/badge/kubernetes-%23326ce5.svg?style=for-the-badge&logo=kubernetes&logoColor=white)](deployments/helm/pi-plane/README.md)          |

`Instance admins` can configure instance settings with [God mode](https://developers.plane.so/self-hosting/govern/instance-admin).

## 🌟 Features

- **Work Items**
  Efficiently create and manage tasks with a robust rich text editor that supports file uploads. Enhance organization and tracking by adding sub-properties and referencing related issues.

- **Cycles**
  Maintain your team’s momentum with Cycles. Track progress effortlessly using burn-down charts and other insightful tools.

- **Modules**
  Simplify complex projects by dividing them into smaller, manageable modules.

- **Views**
  Customize your workflow by creating filters to display only the most relevant issues. Save and share these views with ease.

- **Pages**
  Capture and organize ideas using Pages, complete with a rich text editor. Format text, insert images, add hyperlinks, or convert your notes into actionable items.

- **Analytics**
  Access real-time insights across all your data. Visualize trends, remove blockers, and keep your projects moving forward.

### Added in Pi-Plane

Beyond Plane Community Edition, Pi-Plane adds, among other things:

- **Access and visibility:** Secret, Private and Open projects with access requests, and [sharing a project on the web](docs/web-sharing.md), which an installation can leave out altogether (no Space); only instance admins create workspaces by default (a setting in God Mode).
- **People:** [user groups](docs/user-groups.md) with nesting and group admins, [departments](docs/departments.md) (groups with a code and a colour, at most one per person), work items assigned to a group, and groups mirrored from Microsoft Entra, Google Workspace or an OpenID Connect provider; [people of the company's email domains join its workspace at sign-in](docs/auto-join-workspace.md), without an invite; write to the admins of a workspace from the Help menu.
- **Planning:** relations between work items in several ways, with lag and without loops; project rules (parents stay open until their sub-items are done, blocked items cannot start, who may change an item); [weekend days and durations in working days](docs/working-days.md); dates rolled up from sub-work items on the timeline; [Epics](docs/epics.md), switched on per project, with parent rules checked on the server, a Parent display property, grouping by Parent or Epic, dragging a work item between those groups, adding a work item to a module together with its sub-work items, and Epics left out of module and cycle progress.
- **Tracking:** time tracking with worklogs and time estimates; negated filters; choosing the columns of an export, in the order of your list view; the work item type icon next to the identifier; collapsible Properties and Activity in the work item sidebar, and properties you pin to keep them visible.
- **Setup:** [single sign-on with OpenID Connect](docs/sso.md); people can connect their [Microsoft To Do](docs/microsoft-todo.md); signing up with a password confirms the email address with a code (when email is set up); [duplicating a project's configuration](docs/duplicating-projects.md); [compact work item links](docs/workspace-short-links.md); [Markdown in descriptions and comments](docs/markdown-in-descriptions.md); a custom colour theme, down to individual colours, that can be exported and imported; German (in the formal register) and Belarusian interfaces; [file uploads and their size limit](docs/file-uploads.md); [Azure Blob Storage](docs/azure-blob-storage.md) (and [Google Cloud Storage](deployments/cli/community/README.md#using-your-own-object-storage-aws-s3-google-cloud-storage-azure-blob-storage)); email in the recipient's language, with digests; a Helm chart.

## 🌍 Languages

Pi-Plane is available in more than twenty languages, and the list keeps growing. We add languages regularly and review existing translations as the product evolves.

If your team needs a language that is not available yet, please [submit a feature request](https://github.com/OSM-Piatnica/pi-plane/issues/new?labels=enhancement&template=feature-request.yaml&title=%5Bfeature%5D%3A+) naming the language. Corrections to existing translations from native speakers are just as welcome; please open an issue for those as well.

## 🛠️ Local development

See [CONTRIBUTING](./CONTRIBUTING.md).

## ⚙️ Built with

[![React Router](https://img.shields.io/badge/-React%20Router-CA4245?logo=react-router&style=for-the-badge&logoColor=white)](https://reactrouter.com/)
[![Django](https://img.shields.io/badge/Django-092E20?style=for-the-badge&logo=django&logoColor=green)](https://www.djangoproject.com/)
[![Node JS](https://img.shields.io/badge/node.js-339933?style=for-the-badge&logo=Node.js&logoColor=white)](https://nodejs.org/en)

## 📝 Documentation

Fork-specific documentation lives in [`docs/`](docs) and in the [self-hosting guide](deployments/cli/community/README.md). For everything else, see the upstream [product documentation](https://docs.plane.so/) and [developer documentation](https://developers.plane.so/).

## ❤️ Feedback

Questions, bug reports and feature requests go to [GitHub Issues](https://github.com/OSM-Piatnica/pi-plane/issues). We follow a [Code of Conduct](CODE_OF_CONDUCT.md).

## 🛡️ Security

If you discover a security vulnerability in Pi-Plane, please report it responsibly instead of opening a public issue. See the [Security policy](SECURITY.md) for details.

## 🤝 Contributing

- Report [bugs](https://github.com/OSM-Piatnica/pi-plane/issues/new?labels=bug&template=bug-report.yaml&title=%5Bbug%5D%3A+) or submit [feature requests](https://github.com/OSM-Piatnica/pi-plane/issues/new?labels=enhancement&template=feature-request.yaml&title=%5Bfeature%5D%3A+).
- Upvote [popular feature requests](https://github.com/OSM-Piatnica/pi-plane/issues).

Please read [CONTRIBUTING.md](CONTRIBUTING.md) for details on the process for submitting pull requests.

### Thanks to the Plane contributors

Pi-Plane would not exist without the work of the people who built Plane. Thank you!

<a href="https://github.com/makeplane/plane/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=makeplane/plane" />
</a>

## License

This project is licensed under the [GNU Affero General Public License v3.0](LICENSE.txt). Components shipped under other licences are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
