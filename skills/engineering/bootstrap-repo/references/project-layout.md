# Project layout

Design a source layout where the tree shows two things at a glance: how the app is built (its roles, countable at one depth) and what business it covers (its resources, one depth below). Agents then know where a new feature goes, and a reviewer finds a change under one business name.

Apply it only to source the platform leaves open. Folders the framework or toolchain imposes (routes folders, `src-tauri/`, Xcode target folders, Gradle modules, `Sources/`/`Tests/`) stay exactly as the platform defines them; fit the model around them.

## The model

The tree answers three questions, one per depth.

1. **Units: what is built or run separately?** One folder per service, app target, extension, helper, or OS process (Electron main and renderer are two units). A unit folder holds its entry point and platform files (manifest, plist, entitlements). A single-unit repo skips this level.
2. **Roles: how is each unit built?** A small fixed set, so a reader counts the layers at a glance:
   - **Entry**: starts the unit, wires dependencies, sets up root navigation. Nothing else.
   - **Delivery**: how users, callers, or the OS reach the app. On a server, name folders by resource (routes, jobs). In a UI, name them by user flow or screen, and keep each view with its state, because screens follow flows that cross resources (checkout touches cart, order, payment).
   - **Domain**: business rules and data. Free of UI and transport frameworks; persistence libraries are allowed.
   - **Shared**: no business code. Infrastructure, config, the UI kit.
   - **Contract**: only where code crosses a process or trust boundary (IPC, an API two apps share). Typed messages, validated on the receiving side.
3. **Business: what does the app cover?** Inside Domain, one folder per business resource. A flow spanning two or more resources gets its own use-case folder named after the flow. An outgoing client is named after the service it calls. Delivery reuses these names wherever a screen or route maps to one resource.

## Rules

- Imports flow one way: Entry → Delivery → Domain → Shared. Domain folders use only each other's public entry. Enforce it with the toolchain's modules where they exist (Gradle modules, SwiftPM targets, workspaces), otherwise with a lint rule, so a wrong import fails a check instead of waiting for review.
- A folder appears when real code needs it. Bootstrap creates no empty folders or placeholders; it creates only what the sample test needs, and the plan and the layout file carry the rest.
- Small units collapse: a CLI or a tiny app may be Entry + Domain + Shared, with Delivery folded into Entry.
- Business names come from the spec or the project glossary, not from bootstrap. The examples below show where those names will go.

## Examples

Server API:

```text
cmd/api/  cmd/worker/        entry, one per process
app/http/                    delivery: invoices.go, customers.go
app/jobs/                    delivery: send_reminder.go
domain/invoices/  domain/customers/
domain/billing-run/          use case across invoices + customers
domain/stripeclient/         client, named after the service
shared/                      db, config, logging
```

Web SPA:

```text
src/app/                     entry: main, providers, router
src/pages/                   delivery: invoices-list/, invoice-detail/
src/domain/invoices/         api/, model/, ui/
src/domain/checkout/         use case across cart + payment
src/shared/                  api client, ui kit, config, styles
```

Mobile:

```text
app/                         entry: shell, DI, root navigation
feature/catalog/  feature/checkout/    delivery: screens + view models, by flow
domain/place-order/          use case across cart + order + payment
data/product/  data/order/   resources: repository, remote, local store
core/                        design system, network, database
```

Desktop (Electron):

```text
src/main/                    unit: windows/, ipc/ handlers, os/ (menu, tray, updater)
src/preload/                 unit: exposes the contract only
src/renderer/                unit: views/ by flow, ui/ kit
src/ipc/                     contract: notes.ts, sync.ts
src/core/notes/  src/core/sync-notebook/   domain, runtime-neutral
build/  resources/           packaging, icons
```

CLI or library:

```text
cmd/tool/                    entry: parses args, calls domain
domain/<resource>/           public API of a library lives here
shared/                      config, output formatting
```

## The layout file

Write the chosen layout to its own file in the repo (such as `docs/agents/layout.md`), and link it from the main agent-instructions file with one line saying when to read it: before adding a folder or a feature. Fill this template, keeping a line only for roles that exist:

```markdown
## Layout
- `<entry folder>/`: <one line>
- `<delivery folder>/`: <one line, named by resource or by user flow>
- `<domain folder>/`: one folder per business resource; cross-resource flows in `<use-case>/`
- `<shared folder>/`: no business code
New feature: <which folders it touches, under one name>.
Imports flow <Entry → Delivery → Domain → Shared>; <how it is enforced>.
Platform folders kept as-is: <list>.
```
