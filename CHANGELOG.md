# Changelog

## What's Changed
* build(deps): bump actions/setup-python from 3 to 4 by @dependabot in https://github.com/zachowj/hass-node-red/pull/154
* build(deps): bump actions/stale from 3 to 6 by @dependabot in https://github.com/zachowj/hass-node-red/pull/153
* build(deps): bump GoogleCloudPlatform/release-please-action from 2 to 3 by @dependabot in https://github.com/zachowj/hass-node-red/pull/152
* build(deps): bump pre-commit/action from 2.0.3 to 3.0.0 by @dependabot in https://github.com/zachowj/hass-node-red/pull/151
* build(deps): bump actions/stale from 6 to 7 by @dependabot in https://github.com/zachowj/hass-node-red/pull/159
* Grammar correction by @Z0mbiel0ne in https://github.com/zachowj/hass-node-red/pull/164
* chore: Update version by @zachowj in https://github.com/zachowj/hass-node-red/pull/167

## New Contributors
* @dependabot made their first contribution in https://github.com/zachowj/hass-node-red/pull/154
* @Z0mbiel0ne made their first contribution in https://github.com/zachowj/hass-node-red/pull/164
* @zachowj made their first contribution in https://github.com/zachowj/hass-node-red/pull/167

**Full Changelog**: https://github.com/zachowj/hass-node-red/compare/v1.1.2...v1.1.3

## [6.1.0](https://github.com/zachowj/hass-node-red/compare/v6.0.0...v6.1.0) (2026-12-31)


### Features

* accept state and attributes in values ([@zachowj](https://github.com/zachowj)) ([51075c9](https://github.com/zachowj/hass-node-red/commit/51075c965c50f21abcbbed7e64f9eaaaa3d00460))
* add nodered/info and advertised features ([@zachowj](https://github.com/zachowj)) ([2f0938b](https://github.com/zachowj/hass-node-red/commit/2f0938bfb81b737e2c6b5e79b27384777ea1908a))
* send values on entity_sync and value_change ([@zachowj](https://github.com/zachowj)) ([a870e03](https://github.com/zachowj/hass-node-red/commit/a870e0321f5f8abfad9e8f344280f8a0831b9f9e))


### Bug Fixes

* apply the values sent with a re-discovery ([@zachowj](https://github.com/zachowj)) ([98736ff](https://github.com/zachowj/hass-node-red/commit/98736ff785921824b66731cc7f531d2a509d06a6))
* reject discovery of an unsupported component ([@zachowj](https://github.com/zachowj)) ([d4222a5](https://github.com/zachowj/hass-node-red/commit/d4222a526e599fa9de8506c9116742d200836bc5))


### Documentation

* ask for the diagnostics file in the bug report template ([@zachowj](https://github.com/zachowj)) ([1a6ee18](https://github.com/zachowj/hass-node-red/commit/1a6ee18ba9f8ba42b053b11f629420eaa73e5d84)), refs [#571](https://github.com/zachowj/hass-node-red/issues/571)
* note the remove exception and nodered/info features ([@zachowj](https://github.com/zachowj)) ([b752286](https://github.com/zachowj/hass-node-red/commit/b75228639da48f56a58ef8018872b3e89d61fdbe))
* record that the wire protocol grows by advertised features ([@zachowj](https://github.com/zachowj)) ([9d5e065](https://github.com/zachowj/hass-node-red/commit/9d5e065bfd7c4b0e18a52488c8ae364e7069686a))
* split architecture and coding standards out of AGENTS.md ([@zachowj](https://github.com/zachowj)) ([50626ea](https://github.com/zachowj/hass-node-red/commit/50626ea036c61a7916747bd73e2af493297fc3ec))


### Code Refactoring

* declare entity values in one table per platform ([@zachowj](https://github.com/zachowj)) ([18074e2](https://github.com/zachowj/hass-node-red/commit/18074e2c10ad667c092487c8cd28786867b66b91))
* move input value versioning into its own object ([@zachowj](https://github.com/zachowj)) ([20bb4c9](https://github.com/zachowj/hass-node-red/commit/20bb4c995cf9f0ce2889c70c8f153d3c70682216))


### Tests

* cover unusable saved values and fitting without a value ([@zachowj](https://github.com/zachowj)) ([e1587d7](https://github.com/zachowj/hass-node-red/commit/e1587d785c24528d4eca9c049e6a6589d3776d04))

## [6.0.0](https://github.com/zachowj/hass-node-red/compare/v5.2.1...v6.0.0) (2026-12-29)


### ⚠ BREAKING CHANGES

* Home Assistant 2026.4.0 or newer is required.
* The Sentence node's trigger id (msg.payload by default) is now the spoken text, not an object. Use msg.payload instead of msg.payload.text. For msg.payload.device_id, use the device id output. Other fields of the old object are no longer sent.
* the minimum Home Assistant version is now 2025.12.0.

### Features

* add a diagnostics download ([#495](https://github.com/zachowj/hass-node-red/issues/495)) (@Swamp-Ig) ([a3e2802](https://github.com/zachowj/hass-node-red/commit/a3e280205d5c8b9e6d7d63d891b53d6f6c3df907))
* let a null setting in update_config go back to its default ([#469](https://github.com/zachowj/hass-node-red/issues/469)) (@Swamp-Ig) ([0e4daea](https://github.com/zachowj/hass-node-red/commit/0e4daeac2713a8131a4df9194cbc953671f43235))
* log when a Node-RED server is lost and reconnected ([#508](https://github.com/zachowj/hass-node-red/issues/508)) ([@zachowj](https://github.com/zachowj)) ([dae132b](https://github.com/zachowj/hass-node-red/commit/dae132b455c59a2967a67a4afc4746a8551951e5)), refs [#482](https://github.com/zachowj/hass-node-red/issues/482)
* require Home Assistant 2025.12.0 or newer ([#488](https://github.com/zachowj/hass-node-red/issues/488)) ([@zachowj](https://github.com/zachowj)) ([120b6f6](https://github.com/zachowj/hass-node-red/commit/120b6f6819f8d5ed5517f38537a853ad36bb4772))
* require Home Assistant 2026.4.0 or newer (@Swamp-Ig) ([91e7629](https://github.com/zachowj/hass-node-red/commit/91e76298c14ddaba3e3e873033b8edd3b9237350))
* set has_entity_name without renaming entities (@Swamp-Ig) ([20bfaaf](https://github.com/zachowj/hass-node-red/commit/20bfaaf299754dc36c80085876bed2ddc4a2a3b2))
* translate errors raised to the user ([#504](https://github.com/zachowj/hass-node-red/issues/504)) (@Swamp-Ig) ([a13e7ac](https://github.com/zachowj/hass-node-red/commit/a13e7ac74500bd98182f2101dfd7007793e427e1))


### Bug Fixes

* declare the webhook and websocket_api dependencies ([@zachowj](https://github.com/zachowj)) ([a436882](https://github.com/zachowj/hass-node-red/commit/a436882e9ac2ca21e9ef5e8e4548c153a2663340)), refs [#516](https://github.com/zachowj/hass-node-red/issues/516)
* don't create an entity for a remove of an unknown node ([@zachowj](https://github.com/zachowj)) ([e736824](https://github.com/zachowj/hass-node-red/commit/e736824d8921bad1e14bd4927a4c98b8f81648c3))
* don't fail re-discovery when device_info has no id ([@pcbeingused33](https://github.com/pcbeingused33)) ([f27c20f](https://github.com/zachowj/hass-node-red/commit/f27c20f0acb7ceaa30fafbee2ded21cc646591f5))
* don't lose an entity over a name that isn't text ([@zachowj](https://github.com/zachowj)) ([98034af](https://github.com/zachowj/hass-node-red/commit/98034afdd71d985de895318e2ac3de1734ffa046))
* end every Subscription on disconnect, unsubscribe and unload ([@zachowj](https://github.com/zachowj)) ([cdd2e15](https://github.com/zachowj/hass-node-red/commit/cdd2e15185640637d47c374547b5d6883237ff39))
* give a setting the same effect on every path ([@zachowj](https://github.com/zachowj)) ([79a6c8c](https://github.com/zachowj/hass-node-red/commit/79a6c8cebe9eb748654a0c4cd49ead5ff31c1070))
* give each dynamic sentence run its own response id ([@zachowj](https://github.com/zachowj)) ([22058ae](https://github.com/zachowj/hass-node-red/commit/22058ae58c9589cadceb540c51ecd79388b78807))
* keep a switch's state on attributes-only updates and parse string states (@Swamp-Ig) ([6871b7f](https://github.com/zachowj/hass-node-red/commit/6871b7f3788415dcd01c14a20ad94fcd6071f4f9)), refs [#551](https://github.com/zachowj/hass-node-red/issues/551) [#552](https://github.com/zachowj/hass-node-red/issues/552)
* log routine activity at debug instead of info (@Swamp-Ig) ([4395d8d](https://github.com/zachowj/hass-node-red/commit/4395d8d42abfcb6b2e6d68c43a0933ecabec02ea)), refs [#523](https://github.com/zachowj/hass-node-red/issues/523)
* refuse new entities while the platforms unload ([#522](https://github.com/zachowj/hass-node-red/issues/522)) (@Swamp-Ig) ([22c7901](https://github.com/zachowj/hass-node-red/commit/22c7901685156fbfe6502472270206ef72410e79))
* reject bad settings with invalid_config ([@zachowj](https://github.com/zachowj)) ([e01865e](https://github.com/zachowj/hass-node-red/commit/e01865ea0ea4e15746dfcb3cb82dbd913e19cdee))
* reject non-finite numbers and options that aren't a list ([@zachowj](https://github.com/zachowj)) ([9bf70c8](https://github.com/zachowj/hass-node-red/commit/9bf70c83cd203ba4c6639818ce7ff29f32fd59c8))
* reject Subscriptions while the integration is unloaded ([@zachowj](https://github.com/zachowj)) ([e3e88cf](https://github.com/zachowj/hass-node-red/commit/e3e88cf828fae84c7eeef8f9daa7391fe1cd6fd6))
* remove the startup banner (@Swamp-Ig) ([a46f6de](https://github.com/zachowj/hass-node-red/commit/a46f6de86bd8314f673212497a393ed3d2ef9f71))
* send button presses from the event loop ([#510](https://github.com/zachowj/hass-node-red/issues/510)) ([@zachowj](https://github.com/zachowj)) ([a48e551](https://github.com/zachowj/hass-node-red/commit/a48e55189cc74bdfa0ba9454fc6933a615d0dbdb))
* send the spoken text and device id from sentence triggers ([@zachowj](https://github.com/zachowj)) ([3a38e52](https://github.com/zachowj/hass-node-red/commit/3a38e52953f67610b5fa0c71c056fb87fbcdf526))
* **sensor:** clear a stale last_reset ([@zachowj](https://github.com/zachowj)) ([9e4b415](https://github.com/zachowj/hass-node-red/commit/9e4b415c59f49eb6e571bb18141912180845e9ff))
* **sensor:** show only the date on a date sensor ([@zachowj](https://github.com/zachowj)) ([6344bd9](https://github.com/zachowj/hass-node-red/commit/6344bd9f7adee49889a3ad349b405ebc781c4ee1))
* show number values in the displayed unit ([#496](https://github.com/zachowj/hass-node-red/issues/496)) ([@zachowj](https://github.com/zachowj)) ([cef6dd1](https://github.com/zachowj/hass-node-red/commit/cef6dd14688cfdd04de55ef09db68bdee0f5defa)), refs [#494](https://github.com/zachowj/hass-node-red/issues/494)


### Documentation

* add coverage badge ([@zachowj](https://github.com/zachowj)) ([3570c97](https://github.com/zachowj/hass-node-red/commit/3570c971a5084848eea456a7d145469f8ba79aa8))
* add quality_scale.yaml with the current rule status ([#473](https://github.com/zachowj/hass-node-red/issues/473)) (@Swamp-Ig) ([59fe5f2](https://github.com/zachowj/hass-node-red/commit/59fe5f2704dc6f966108d3a8570e60c979042373))
* correct availability, entity ID and diagnostics details ([@zachowj](https://github.com/zachowj)) ([ab977c4](https://github.com/zachowj/hass-node-red/commit/ab977c4a9f2c0a4b54e4b43b6225267cd2069ae7)), refs [#540](https://github.com/zachowj/hass-node-red/issues/540)
* cover the Marketplace, use site links and update the tip image ([@zachowj](https://github.com/zachowj)) ([0673cf4](https://github.com/zachowj/hass-node-red/commit/0673cf4de1269ec1140ac40b19ecbacf50de3cb0)), refs [#540](https://github.com/zachowj/hass-node-red/issues/540)
* document removal, data updates, examples, limitations and use cases ([@zachowj](https://github.com/zachowj)) ([1441402](https://github.com/zachowj/hass-node-red/commit/1441402edce2d164d7204695314cb754f2e3b2cf)), refs [#533](https://github.com/zachowj/hass-node-red/issues/533) [#534](https://github.com/zachowj/hass-node-red/issues/534) [#535](https://github.com/zachowj/hass-node-red/issues/535) [#536](https://github.com/zachowj/hass-node-red/issues/536) [#537](https://github.com/zachowj/hass-node-red/issues/537) [#538](https://github.com/zachowj/hass-node-red/issues/538)
* hide the README install steps in the Marketplace ([@zachowj](https://github.com/zachowj)) ([caa6041](https://github.com/zachowj/hass-node-red/commit/caa60419bc2b529389a09d82e96355cfd2eac53c)), refs [#540](https://github.com/zachowj/hass-node-red/issues/540)
* merge agent guidance into AGENTS.md ([@zachowj](https://github.com/zachowj)) ([1ee5178](https://github.com/zachowj/hass-node-red/commit/1ee51788af57b560b7421042159ac277ff6d58be))
* move ADRs and agent notes to agents/ ([@zachowj](https://github.com/zachowj)) ([0f35489](https://github.com/zachowj/hass-node-red/commit/0f354893d287b4d771f147b1f7d3100d41e763a3)), refs [#539](https://github.com/zachowj/hass-node-red/issues/539)
* point links at the reorganized node-red-contrib docs ([@zachowj](https://github.com/zachowj)) ([000e63c](https://github.com/zachowj/hass-node-red/commit/000e63cdc703a3308386b642d91082d617271d66))
* **readme:** fix list indentation and codecov link ([@zachowj](https://github.com/zachowj)) ([2d238a4](https://github.com/zachowj/hass-node-red/commit/2d238a4b6fe77a16ca350e4fd0be52c214564f20))
* record why we follow the quality scale ([#512](https://github.com/zachowj/hass-node-red/issues/512)) ([@zachowj](https://github.com/zachowj)) ([32dc28c](https://github.com/zachowj/hass-node-red/commit/32dc28c95bf95850de4d34f57d5ad2953e0c8454))
* replace broken Buy Me a Coffee badge image ([@zachowj](https://github.com/zachowj)) ([c51e7d0](https://github.com/zachowj/hass-node-red/commit/c51e7d0809fb7ca0085481ddebb07a7935bdafeb))
* trim the README and delete info.md ([@zachowj](https://github.com/zachowj)) ([31d9284](https://github.com/zachowj/hass-node-red/commit/31d92844438fca1aa0e6aabf8be5053a6f385483)), refs [#542](https://github.com/zachowj/hass-node-red/issues/542)
* write the integration documentation pages ([@zachowj](https://github.com/zachowj)) ([8f81433](https://github.com/zachowj/hass-node-red/commit/8f81433ec4adb8620a1bb9b058553351fc248047)), refs [#540](https://github.com/zachowj/hass-node-red/issues/540)


### Code Refactoring

* apply number settings through one apply step ([@zachowj](https://github.com/zachowj)) ([0041318](https://github.com/zachowj/hass-node-red/commit/00413189309f0d45bf230184f0509fd2a0a3ed80))
* drop the sentence trigger fallback for HA before 2026.3 (@Swamp-Ig) ([1ef7a5e](https://github.com/zachowj/hass-node-red/commit/1ef7a5efda1f1b572c38c9c31aa7ddec9b952642))
* keep shared state in the config entry's runtime_data (@Swamp-Ig) ([7eb5873](https://github.com/zachowj/hass-node-red/commit/7eb5873110b7f0ac478d92f136b096876856505c))
* move server connection tracking into server.py ([#515](https://github.com/zachowj/hass-node-red/issues/515)) ([@zachowj](https://github.com/zachowj)) ([5bb5127](https://github.com/zachowj/hass-node-red/commit/5bb5127d242747b6a43d3e4d98b175d3e69b5d10)), refs [#509](https://github.com/zachowj/hass-node-red/issues/509)
* register the config flow through domain=DOMAIN ([#514](https://github.com/zachowj/hass-node-red/issues/514)) ([@zachowj](https://github.com/zachowj)) ([1cdea64](https://github.com/zachowj/hass-node-red/commit/1cdea645eb76ab61396a2f0a55e174813f56bcb6)), refs [#505](https://github.com/zachowj/hass-node-red/issues/505)
* register the trigger service in async_setup ([#507](https://github.com/zachowj/hass-node-red/issues/507)) ([@zachowj](https://github.com/zachowj)) ([50ed04f](https://github.com/zachowj/hass-node-red/commit/50ed04f29924b74602ed5cb06d3289335240fe21))
* remove the sentence trigger fallback for Home Assistant before 2025.10 ([@zachowj](https://github.com/zachowj)) ([4395fc8](https://github.com/zachowj/hass-node-red/commit/4395fc89d32a43342864450224bb5d7b27d5bacf)), refs [#477](https://github.com/zachowj/hass-node-red/issues/477)
* set single_config_entry in the manifest ([#506](https://github.com/zachowj/hass-node-red/issues/506)) ([@zachowj](https://github.com/zachowj)) ([9577952](https://github.com/zachowj/hass-node-red/commit/95779522d412678a37844d3440a0f44089ed2555)), refs [#479](https://github.com/zachowj/hass-node-red/issues/479)


### Tests

* check pins copied from Home Assistant manifests ([@zachowj](https://github.com/zachowj)) ([7647216](https://github.com/zachowj/hass-node-red/commit/7647216168b9d300d6f80980bd89c1683fd05463))
* cover device info on redeploy and failures that mustn't stop the others (@Swamp-Ig) ([7def7b4](https://github.com/zachowj/hass-node-red/commit/7def7b49279075f42956b5dee6bbb270c51a211b))
* move to Home Assistant's pytest-homeassistant package ([#487](https://github.com/zachowj/hass-node-red/issues/487)) ([@zachowj](https://github.com/zachowj)) ([d32c1ce](https://github.com/zachowj/hass-node-red/commit/d32c1ce1286290ccea7b951f5822756d9358d6c6))
* parametrize missing device_info id cases and assert exact friendly_name ([@pcbeingused33](https://github.com/pcbeingused33)) ([d79ca69](https://github.com/zachowj/hass-node-red/commit/d79ca69bc11c81be07b552e14da2376a6fc45204))
* pin habluetooth to the version Home Assistant uses (@Swamp-Ig) ([9c0b866](https://github.com/zachowj/hass-node-red/commit/9c0b866dfaf522233c1a967e15ee5747c7cc1c81))
* **sensor:** cover numeric timestamp on date sensor ([@zachowj](https://github.com/zachowj)) ([1820ddc](https://github.com/zachowj/hass-node-red/commit/1820ddc1b26c310c6675619d934712bbeaa88813))
* trigger re-discovery errors without an empty device_info ([@zachowj](https://github.com/zachowj)) ([9d0d9c2](https://github.com/zachowj/hass-node-red/commit/9d0d9c28ff447487b7ada1562d928b05cee0f5dc))


### Continuous Integration

* add /take, /assign-me and /sub issue commands ([#493](https://github.com/zachowj/hass-node-red/issues/493)) ([@zachowj](https://github.com/zachowj)) ([8e4dfd8](https://github.com/zachowj/hass-node-red/commit/8e4dfd8f0810cbbf0a5379ce3ad1ff1d740afa0e))
* add a pull request template and check PR titles ([#568](https://github.com/zachowj/hass-node-red/issues/568)) ([@zachowj](https://github.com/zachowj)) ([fccd86c](https://github.com/zachowj/hass-node-red/commit/fccd86c1000c7803597a75f13a18fb47f3ff84b2))
* add Codecov config with a project coverage check and total in the PR comment (@Swamp-Ig) ([52fad7d](https://github.com/zachowj/hass-node-red/commit/52fad7d5a2579112c03a0ee07cd7def53c63561c))
* add New Contributors to release notes ([@zachowj](https://github.com/zachowj)) ([23cc768](https://github.com/zachowj/hass-node-red/commit/23cc768677aa25a6f8eaba271d2a17e8f8d25bb9))
* add strict mypy check for an explicit list of modules ([#485](https://github.com/zachowj/hass-node-red/issues/485)) ([@zachowj](https://github.com/zachowj)) ([37d5956](https://github.com/zachowj/hass-node-red/commit/37d595695cf513455af8d11dd07923d166e8c263))
* check quality_scale.yaml with hassfest's rules ([#484](https://github.com/zachowj/hass-node-red/issues/484)) (@Swamp-Ig) ([99efd43](https://github.com/zachowj/hass-node-red/commit/99efd43204f2ee93b1a09945326cee4b6dd58bc8))
* make /take tolerant of extra lines and remove triage labels ([@zachowj](https://github.com/zachowj)) ([97b0865](https://github.com/zachowj/hass-node-red/commit/97b08658f2882bd71fc20ee89b438948fb8d51b3))
* only comment on PRs when coverage drops or the patch is uncovered ([@zachowj](https://github.com/zachowj)) ([cb880d9](https://github.com/zachowj/hass-node-red/commit/cb880d962b2e8a961f60638a4b629cb8dd8ffefe))
* pin the hassfest image for the quality scale check ([#492](https://github.com/zachowj/hass-node-red/issues/492)) (@Swamp-Ig) ([2e88dce](https://github.com/zachowj/hass-node-red/commit/2e88dce717f90ec2149ea28e65a6adf35f6ce62e))
* redeploy the docs site when docs/ changes ([@zachowj](https://github.com/zachowj)) ([3eb1fb2](https://github.com/zachowj/hass-node-red/commit/3eb1fb2f1f3a9415e3d4e03075add6e2ca7e82c4))
* rename waiting-for-response label to needs-info ([#470](https://github.com/zachowj/hass-node-red/issues/470)) ([@zachowj](https://github.com/zachowj)) ([238eed0](https://github.com/zachowj/hass-node-red/commit/238eed0a3b3628dddbb765e430fd925a19eb2f3e))
* report branch coverage to Codecov ([@zachowj](https://github.com/zachowj)) ([1e6f854](https://github.com/zachowj/hass-node-red/commit/1e6f8546b0082b4be287762c053967528c5cd41e))
* run the type check in its own job with a pinned Home Assistant ([#486](https://github.com/zachowj/hass-node-red/issues/486)) ([@zachowj](https://github.com/zachowj)) ([0b91ea1](https://github.com/zachowj/hass-node-red/commit/0b91ea1ab0569244646af91d3e404f709b2bb97b))
* show commit authors in the release notes ([#503](https://github.com/zachowj/hass-node-red/issues/503)) ([@zachowj](https://github.com/zachowj)) ([6019577](https://github.com/zachowj/hass-node-red/commit/6019577a1b0a6a40e8c2e7119805a70d97bdc1f4))
* stop Renovate bumping .python-version ([@zachowj](https://github.com/zachowj)) ([86d4d30](https://github.com/zachowj/hass-node-red/commit/86d4d309331b48d62e8051ca7976ee1a32c250af))
* stop running the checks twice on pull requests ([#513](https://github.com/zachowj/hass-node-red/issues/513)) ([@zachowj](https://github.com/zachowj)) ([1485796](https://github.com/zachowj/hass-node-red/commit/1485796e318846e430f56265565f4d15e192e04e))
* type check entity, number and text ([#499](https://github.com/zachowj/hass-node-red/issues/499)) ([@zachowj](https://github.com/zachowj)) ([f4b11cb](https://github.com/zachowj/hass-node-red/commit/f4b11cb9ef77a36b4c1d1a1711329757bf3800b4))
* type check five more modules ([#497](https://github.com/zachowj/hass-node-red/issues/497)) ([@zachowj](https://github.com/zachowj)) ([89df054](https://github.com/zachowj/hass-node-red/commit/89df0540cd9e896f3283483f9ffa534c4d23e8eb))
* type check sensor, time and binary_sensor ([#498](https://github.com/zachowj/hass-node-red/issues/498)) ([@zachowj](https://github.com/zachowj)) ([f5f7c33](https://github.com/zachowj/hass-node-red/commit/f5f7c3329b7d55dcdda5873effd3d1c587a7d602))
* type check sentence and mark strict-typing done ([#500](https://github.com/zachowj/hass-node-red/issues/500)) ([@zachowj](https://github.com/zachowj)) ([4395fc8](https://github.com/zachowj/hass-node-red/commit/4395fc89d32a43342864450224bb5d7b27d5bacf))
* type check the whole integration ([#502](https://github.com/zachowj/hass-node-red/issues/502)) ([@zachowj](https://github.com/zachowj)) ([69d7f85](https://github.com/zachowj/hass-node-red/commit/69d7f85d4d4cda70519ce0488ef5417b5de3790e))
* upload test coverage to Codecov ([@zachowj](https://github.com/zachowj)) ([522bb14](https://github.com/zachowj/hass-node-red/commit/522bb14d0c8e3c81dafa671020c0eea302f2d80c))
* upload test results to Codecov Test Analytics ([@zachowj](https://github.com/zachowj)) ([35899a0](https://github.com/zachowj/hass-node-red/commit/35899a08e1f974bbe8c19ce5f333a41beebd4b1d))
* warn about commit messages that aren't conventional ([@zachowj](https://github.com/zachowj)) ([b6aae9e](https://github.com/zachowj/hass-node-red/commit/b6aae9e69d5532fcb2a28886326ceb5aa837a064))


### Miscellaneous Chores

* **deps:** update dependency types-python-dateutil to v2.9.0.20261223 ([@renovate](https://github.com/renovate)[bot]) ([34e59af](https://github.com/zachowj/hass-node-red/commit/34e59aff25e0b24994a84d461b63cc913968e63c))
* **deps:** update home assistant to v2026.12.3 ([@renovate](https://github.com/renovate)[bot]) ([e63a885](https://github.com/zachowj/hass-node-red/commit/e63a885eac8b4b65d577f69a42bb9d2998239303))
* **deps:** update home assistant to v2026.12.4 ([@renovate](https://github.com/renovate)[bot]) ([84f1b80](https://github.com/zachowj/hass-node-red/commit/84f1b8037c7fcd0ed6b6af35464981a2608cf4a8))
* **deps:** update pre-commit hook astral-sh/ruff-pre-commit to v0.17.8 ([@renovate](https://github.com/renovate)[bot]) ([997d95f](https://github.com/zachowj/hass-node-red/commit/997d95f94130213d2ca760b7ba51cff120600eb0))
* drop the chmod from scripts/setup ([#490](https://github.com/zachowj/hass-node-red/issues/490)) ([@zachowj](https://github.com/zachowj)) ([021d854](https://github.com/zachowj/hass-node-red/commit/021d854532bb28028a81bfc2c99a4ee2d835e6c3))
* install the matching test package in scripts/version ([#491](https://github.com/zachowj/hass-node-red/issues/491)) ([@zachowj](https://github.com/zachowj)) ([2e3b231](https://github.com/zachowj/hass-node-red/commit/2e3b231584a5508b30bc7fd89c9410878e608e7c))
* set PARALLEL_UPDATES on every platform ([#511](https://github.com/zachowj/hass-node-red/issues/511)) ([@zachowj](https://github.com/zachowj)) ([987a355](https://github.com/zachowj/hass-node-red/commit/987a3553967a5e28976dcb8897599954bb70bb93)), refs [#483](https://github.com/zachowj/hass-node-red/issues/483)

## [5.2.1](https://github.com/zachowj/hass-node-red/compare/v5.2.0...v5.2.1) (2026-12-14)


### Code Refactoring

* remove unreachable change_entity_type discovery path ([#461](https://github.com/zachowj/hass-node-red/issues/461)) ([77ff769](https://github.com/zachowj/hass-node-red/commit/77ff76903fc600eeb7f51cc0daa906425954c36a))


### Continuous Integration

* label bug reports needs-triage and drop project board sync ([#466](https://github.com/zachowj/hass-node-red/issues/466)) ([10300c4](https://github.com/zachowj/hass-node-red/commit/10300c4b141dad2e85fbd47bf020ddd69eff805f))


### Miscellaneous Chores

* **deps:** update actions/cache action to v6 ([#467](https://github.com/zachowj/hass-node-red/issues/467)) ([8446b8c](https://github.com/zachowj/hass-node-red/commit/8446b8cea2e6e670c36ecca776f2447e3f78a1be))
* **deps:** update pre-commit hook astral-sh/ruff-pre-commit to v0.17.7 ([#464](https://github.com/zachowj/hass-node-red/issues/464)) ([ce78aa6](https://github.com/zachowj/hass-node-red/commit/ce78aa6c968fbf4a62822112566e7d1c3dd11d89))
* **deps:** update python tool constraint to v3.15.3 ([#465](https://github.com/zachowj/hass-node-red/issues/465)) ([fad67c7](https://github.com/zachowj/hass-node-red/commit/fad67c7ae82fecfbf31e75ba430b309df8af621b))

## [5.2.0](https://github.com/zachowj/hass-node-red/compare/v5.1.0...v5.2.0) (2026-12-12)


### Features

* suggest entity_id from config object_id ([#458](https://github.com/zachowj/hass-node-red/issues/458)) ([55e35e9](https://github.com/zachowj/hass-node-red/commit/55e35e938248b74ed2d0613ec01b5009cfbf7279)), closes [#340](https://github.com/zachowj/hass-node-red/issues/340)


### Documentation

* add agent skills configuration ([e242bbc](https://github.com/zachowj/hass-node-red/commit/e242bbc4402f6dd87ef67e39bb322563618356d3))
* add CLAUDE.md and update copilot instructions ([577e224](https://github.com/zachowj/hass-node-red/commit/577e2243f98e9b9596b7795f87bafa104a1983d1))


### Continuous Integration

* add issues to the project board automatically ([#455](https://github.com/zachowj/hass-node-red/issues/455)) ([a3d5051](https://github.com/zachowj/hass-node-red/commit/a3d5051df200f5fd103023495bd92222217eecaf))
* fix GitHub Actions warnings ([#459](https://github.com/zachowj/hass-node-red/issues/459)) ([712e993](https://github.com/zachowj/hass-node-red/commit/712e9933cbc9f0b4ba7e07944433bf4d15091703))
* label new issues for triage and put them in the Triage column ([#457](https://github.com/zachowj/hass-node-red/issues/457)) ([b073418](https://github.com/zachowj/hass-node-red/commit/b073418d8aae06bea29e1abeb8993a05b711017f))
* remove project board weekly report skip condition ([#460](https://github.com/zachowj/hass-node-red/issues/460)) ([5450e84](https://github.com/zachowj/hass-node-red/commit/5450e84ea9bce0bea79781c3494bc05e87fd66c9))


### Miscellaneous Chores

* **deps:** update astral-sh/setup-uv action to v10.4.2 ([#452](https://github.com/zachowj/hass-node-red/issues/452)) ([3469811](https://github.com/zachowj/hass-node-red/commit/346981141f3566099019f4ce56a5b8ebc3cf4232))
* **devcontainer:** add devcontainer lock file ([ef27857](https://github.com/zachowj/hass-node-red/commit/ef27857a771c4d0218e68d63ab28f72a292e3fcf))

## [5.1.0](https://github.com/zachowj/hass-node-red/compare/v5.0.0...v5.1.0) (2026-12-01)


### Features

* apply values set in Home Assistant and keep value versions for number, text, select and time ([#449](https://github.com/zachowj/hass-node-red/issues/449)) ([51e145f](https://github.com/zachowj/hass-node-red/commit/51e145ff5f350a0a3162e8079e6ce16535f86672))
* partial updates, restore and defaults for number, text, select and time ([#443](https://github.com/zachowj/hass-node-red/issues/443)) ([a2d568c](https://github.com/zachowj/hass-node-red/commit/a2d568c5bba2001abcc4c25464bf6d68f063f595))


### Bug Fixes

* **websocket:** keep the announced contrib version per connection ([#444](https://github.com/zachowj/hass-node-red/issues/444)) ([9225d6c](https://github.com/zachowj/hass-node-red/commit/9225d6c485441fc0f522bc725c70d90be4c25e4f))


### Miscellaneous Chores

* add python version constraint to configuration ([a4d6d2f](https://github.com/zachowj/hass-node-red/commit/a4d6d2f403d81422324b47b5fdf1174e794bb6ed))
* **deps:** update astral-sh/setup-uv action to v10.4.0 ([#446](https://github.com/zachowj/hass-node-red/issues/446)) ([1123a13](https://github.com/zachowj/hass-node-red/commit/1123a13d11418291d7775f03ebcd163a80bd4419))
* **deps:** update pre-commit hook astral-sh/ruff-pre-commit to v0.17.6 ([#445](https://github.com/zachowj/hass-node-red/issues/445)) ([16668e3](https://github.com/zachowj/hass-node-red/commit/16668e32db0c1f8869bb8d4aff40cd5417c731b3))
* refactor test workflows by removing redundant inputs and adding beta validation ([781001f](https://github.com/zachowj/hass-node-red/commit/781001f6dc4649798795c754eab9e85f54cd1058))
* update renovate configuration to disable dependency dashboard ([2aa710c](https://github.com/zachowj/hass-node-red/commit/2aa710c212e1a285a0cb9c36b341eec9eb486ea3))

## [5.0.0](https://github.com/zachowj/hass-node-red/compare/v4.3.3...v5.0.0) (2026-11-19)


### ⚠ BREAKING CHANGES

* Entity updates that fail Home Assistant validation now return errors instead of being silently acknowledged. This includes invalid sensor values, overly long states, invalid select options, unparseable dates/timestamps/times, and text values that violate length or pattern constraints. Text values that were previously truncated are now rejected.

### Bug Fixes

* **discovery:** forget nodes whose entity add is aborted ([#429](https://github.com/zachowj/hass-node-red/issues/429)) ([c407dce](https://github.com/zachowj/hass-node-red/commit/c407dce546fff8ea9efbdbb9950f2eab579724bb))
* Remove deprecated connection class ([#430](https://github.com/zachowj/hass-node-red/issues/430)) ([4d256ef](https://github.com/zachowj/hass-node-red/commit/4d256ef1c532bcf486ffc72fde409af5092cc91c))
* reply with an error when Home Assistant rejects an entity update ([#433](https://github.com/zachowj/hass-node-red/issues/433)) ([6ce4718](https://github.com/zachowj/hass-node-red/commit/6ce4718d541d2e5a82102323cec663ca2e6f7f69))
* **websocket:** look up the removed device by config entry ([#437](https://github.com/zachowj/hass-node-red/issues/437)) ([9d65b47](https://github.com/zachowj/hass-node-red/commit/9d65b47c9da5f722e0e47f01d39862c27111dd6b))
* **websocket:** report device triggers that fail to attach ([#435](https://github.com/zachowj/hass-node-red/issues/435)) ([3e0ad1d](https://github.com/zachowj/hass-node-red/commit/3e0ad1d48e5b130c13d8155e19c4fc2dc31950f6))


### Miscellaneous Chores

* **deps:** update astral-sh/setup-uv action to v10 ([#440](https://github.com/zachowj/hass-node-red/issues/440)) ([6f4882f](https://github.com/zachowj/hass-node-red/commit/6f4882fbba5a80d3c25739320b4d18772188872d))
* **deps:** update pre-commit hook astral-sh/ruff-pre-commit to v0.17.4 ([#431](https://github.com/zachowj/hass-node-red/issues/431)) ([dd447fa](https://github.com/zachowj/hass-node-red/commit/dd447fa3dcf4c37aee4c97abb32fd6641bf226a6))
* **deps:** update pre-commit hook astral-sh/ruff-pre-commit to v0.17.5 ([#438](https://github.com/zachowj/hass-node-red/issues/438)) ([417df86](https://github.com/zachowj/hass-node-red/commit/417df863f976af1c379990bee183346c97b8acac))

## [4.3.3](https://github.com/zachowj/hass-node-red/compare/v4.3.2...v4.3.3) (2026-11-06)


### Bug Fixes

* **discovery:** reject invalid states and recreate removed entities ([#428](https://github.com/zachowj/hass-node-red/issues/428)) ([ebb53c2](https://github.com/zachowj/hass-node-red/commit/ebb53c257401dff31c165c37ea9f3ac169cbbde4))


### Code Refactoring

* replace dispatcher signals with direct calls ([#427](https://github.com/zachowj/hass-node-red/issues/427)) ([6f36dbd](https://github.com/zachowj/hass-node-red/commit/6f36dbd64b228aad39c757cef3b0aa62a27634be))


### Continuous Integration

* **pre-commit:** pre-commit autoupdate ([#422](https://github.com/zachowj/hass-node-red/issues/422)) ([c8b51a7](https://github.com/zachowj/hass-node-red/commit/c8b51a782b5d5d16f6b5f5ee6e936089001042a3))


### Miscellaneous Chores

* migrate from Dependabot to Renovate for dependency management ([0ff318c](https://github.com/zachowj/hass-node-red/commit/0ff318cd208c601649b295d66202a9b7690ce65a))

## [4.3.2](https://github.com/zachowj/hass-node-red/compare/v4.3.1...v4.3.2) (2026-10-12)


### Miscellaneous Chores

* update Python version to 3.14 in devcontainer and workflows ([482adb5](https://github.com/zachowj/hass-node-red/commit/482adb586eb75ab33e599233fa7abfe9f55c1636))

## [4.3.1](https://github.com/zachowj/hass-node-red/compare/v4.3.0...v4.3.1) (2026-10-12)


### Bug Fixes

* **websocket:** keep announced contrib_version off the config entry ([#419](https://github.com/zachowj/hass-node-red/issues/419)) ([669f0af](https://github.com/zachowj/hass-node-red/commit/669f0afc93337b08f5c0ddd3cbe2684827ede26f)), closes [#416](https://github.com/zachowj/hass-node-red/issues/416)


### Continuous Integration

* **pre-commit:** pre-commit autoupdate ([#417](https://github.com/zachowj/hass-node-red/issues/417)) ([a2ff1ec](https://github.com/zachowj/hass-node-red/commit/a2ff1ec200bde503fcaf4bd00ea200b35f6a34cd))

## [4.3.0](https://github.com/zachowj/hass-node-red/compare/v4.2.3...v4.3.0) (2026-09-29)


### Features

* **entity:** optional available on nodered/entity ([689fb6a](https://github.com/zachowj/hass-node-red/commit/689fb6af7d12916c33cd8bd2caf091d7b843e08f))
* **websocket:** store contrib version from nodered/version ([#408](https://github.com/zachowj/hass-node-red/issues/408)) ([9168920](https://github.com/zachowj/hass-node-red/commit/916892024e372e68b6eb09b60506f5694d70ea95))


### Bug Fixes

* Fix incorrect async_remove_config_entry_device signature causing device removal failure ([064f329](https://github.com/zachowj/hass-node-red/commit/064f329eb9d75ded5faf976707755f1d95b7478f)), closes [#398](https://github.com/zachowj/hass-node-red/issues/398)
* Fix permanent entity remove to clear registry entries. ([c743bc4](https://github.com/zachowj/hass-node-red/commit/c743bc4a6b313ea1eb5cb603e6d002a284e2cfa7))
* Update tests for async_remove_config_entry_device signature ([d518891](https://github.com/zachowj/hass-node-red/commit/d518891e691e31981d73de96cd4ecb681fbc4342))


### Styles

* Fix ruff issues ([82ff4e6](https://github.com/zachowj/hass-node-red/commit/82ff4e6b7bb4e0fbc46b938122019e5cb898b4b9))


### Build System

* **deps:** bump actions/checkout from 6 to 7 ([#399](https://github.com/zachowj/hass-node-red/issues/399)) ([31628af](https://github.com/zachowj/hass-node-red/commit/31628af5aea355363b16b23c939f95cc69659c86))
* **deps:** bump actions/github-script from 8 to 9 ([#396](https://github.com/zachowj/hass-node-red/issues/396)) ([55baa46](https://github.com/zachowj/hass-node-red/commit/55baa4660fbdd08461a995b63c7e98eb3fa9b593))
* **deps:** bump actions/setup-python from 6 to 7 ([#405](https://github.com/zachowj/hass-node-red/issues/405)) ([6121800](https://github.com/zachowj/hass-node-red/commit/6121800f4e09cbee07aac09318e21c1c8c25489b))
* **deps:** bump actions/stale from 10 to 11 ([#411](https://github.com/zachowj/hass-node-red/issues/411)) ([8941ff9](https://github.com/zachowj/hass-node-red/commit/8941ff9f6e5112e3726a1314e6d3ad5e3685a3de))
* **deps:** bump colorlog from 6.10.1 to 6.12.0 ([#406](https://github.com/zachowj/hass-node-red/issues/406)) ([b412fc8](https://github.com/zachowj/hass-node-red/commit/b412fc8602a33dca9b53efc114a64f97549c9e1d))
* **deps:** bump GoogleCloudPlatform/release-please-action from 4 to 5 ([#397](https://github.com/zachowj/hass-node-red/issues/397)) ([180e854](https://github.com/zachowj/hass-node-red/commit/180e85442390180a949b4e1741c6eb5d313670c1))


### Continuous Integration

* **pre-commit:** pre-commit autoupdate ([#394](https://github.com/zachowj/hass-node-red/issues/394)) ([21e3f36](https://github.com/zachowj/hass-node-red/commit/21e3f36ca88a7d526f8e968ed8b36d8b935dc166))
* **pre-commit:** pre-commit autoupdate ([#404](https://github.com/zachowj/hass-node-red/issues/404)) ([a6fac96](https://github.com/zachowj/hass-node-red/commit/a6fac96ccfa0ae25950a2fa19830f9e11f1f9363))
* **pre-commit:** pre-commit autoupdate ([#410](https://github.com/zachowj/hass-node-red/issues/410)) ([77d154f](https://github.com/zachowj/hass-node-red/commit/77d154f69b2d2e5605de35e0da5e96928f26f50d))
* **pre-commit:** pre-commit autoupdate ([#415](https://github.com/zachowj/hass-node-red/issues/415)) ([55b6e54](https://github.com/zachowj/hass-node-red/commit/55b6e54a947fa841a89eb730c865c76c99fefc50))

## [4.2.3](https://github.com/zachowj/hass-node-red/compare/v4.2.2...v4.2.3) (2026-03-03)


### Bug Fixes

* **sentence:** add backwards compatibility for TriggerDetails in conversation integration ([ac4c212](https://github.com/zachowj/hass-node-red/commit/ac4c21224cccbc5ba16fbc8176cda13ae268e0c0)), closes [#393](https://github.com/zachowj/hass-node-red/issues/393)


### Code Refactoring

* **version:** enhance version management and error handling in installation script ([7f4823a](https://github.com/zachowj/hass-node-red/commit/7f4823a485537818cd4f3b5cdbfa1e40a9169de6))


### Tests

* **websocket:** add tests for webhook allowed methods validation and device trigger removal on connection close ([80580dd](https://github.com/zachowj/hass-node-red/commit/80580dddcf75728cd6b3dbd477ed11ab6d572540))


### Continuous Integration

* **pre-commit:** pre-commit autoupdate ([#387](https://github.com/zachowj/hass-node-red/issues/387)) ([fe8216a](https://github.com/zachowj/hass-node-red/commit/fe8216a80c326f0e9447a4948b208f59cc885d0d))
* **pre-commit:** pre-commit autoupdate ([#389](https://github.com/zachowj/hass-node-red/issues/389)) ([b914867](https://github.com/zachowj/hass-node-red/commit/b9148676978b47fd91d39bd0c247d8eb38fdfdba))
* **pre-commit:** pre-commit autoupdate ([#390](https://github.com/zachowj/hass-node-red/issues/390)) ([435a165](https://github.com/zachowj/hass-node-red/commit/435a165dcf1c74c46cdec4bc7e132e0b8b0f001f))
* **pre-commit:** pre-commit autoupdate ([#391](https://github.com/zachowj/hass-node-red/issues/391)) ([b1b227f](https://github.com/zachowj/hass-node-red/commit/b1b227f5a2675ee616452cfb5608a819ed2cc925))

## [4.2.2](https://github.com/zachowj/hass-node-red/compare/v4.2.1...v4.2.2) (2026-01-05)


### Bug Fixes

* **device_trigger:** add Context type hint to forward_trigger function ([558308c](https://github.com/zachowj/hass-node-red/commit/558308c697082ed60e5e85cb1821bb8f19fc2130))
* **text:** enforce maximum state length for text entities ([629a9e9](https://github.com/zachowj/hass-node-red/commit/629a9e93a4e58a0f90328a8fed2dee8d6afa77cf))


### Tests

* refactor tests for select and switch entities to improve clarity and structure ([4074c4d](https://github.com/zachowj/hass-node-red/commit/4074c4d62e6286f6cb639cfe58950c53d0f66ed4))
* refactor tests to improve clarity and structure ([a055bc0](https://github.com/zachowj/hass-node-red/commit/a055bc081c2f7975958643ac86927991e0495c25))
* replace direct FakeConnection instantiation with fixture usage ([042b7f7](https://github.com/zachowj/hass-node-red/commit/042b7f78906e80227ff7d3202fc7cd26df94ed68))

## [4.2.1](https://github.com/zachowj/hass-node-red/compare/v4.2.0...v4.2.1) (2026-01-04)


### Bug Fixes

* **webhook:** correct payload data in webhook response ([f5bbcb7](https://github.com/zachowj/hass-node-red/commit/f5bbcb7afbdaec6503eec281abb47bd324c05f17))
* **webhook:** unregister webhooks when integration is unloaded ([f5bbcb7](https://github.com/zachowj/hass-node-red/commit/f5bbcb7afbdaec6503eec281abb47bd324c05f17))

## [4.2.0](https://github.com/zachowj/hass-node-red/compare/v4.1.5...v4.2.0) (2026-01-03)


### Features

* **number:** allow dynamic updates of min, max, step, mode, and unit ([7539127](https://github.com/zachowj/hass-node-red/commit/7539127a9232a42481d56b4d15d532ed37bf7a42))
* **sensor:** accept numeric and ISO timestamp values for date and timestamp ([7539127](https://github.com/zachowj/hass-node-red/commit/7539127a9232a42481d56b4d15d532ed37bf7a42))


### Bug Fixes

* **text:** handle numeric values without throwing errors ([7539127](https://github.com/zachowj/hass-node-red/commit/7539127a9232a42481d56b4d15d532ed37bf7a42))


### Documentation

* Correct search term to 'hass-node-red' in README ([8a05951](https://github.com/zachowj/hass-node-red/commit/8a05951171d74ef6756dd179e3a7d70e6115cc27)), closes [#382](https://github.com/zachowj/hass-node-red/issues/382)
* Revise Node-RED installation steps in README ([#377](https://github.com/zachowj/hass-node-red/issues/377)) ([e89e76b](https://github.com/zachowj/hass-node-red/commit/e89e76bf1b3a60b53af8bdc3b877e50c687397ca))


### Styles

* fix ruff linting issues ([7539127](https://github.com/zachowj/hass-node-red/commit/7539127a9232a42481d56b4d15d532ed37bf7a42)), closes [#383](https://github.com/zachowj/hass-node-red/issues/383)
* update code to comply with new Ruff rules ([4563bac](https://github.com/zachowj/hass-node-red/commit/4563bacb09062d52389fe3436dab9add16fbd906))


### Code Refactoring

* extract NodeRedEntity into separate module ([7539127](https://github.com/zachowj/hass-node-red/commit/7539127a9232a42481d56b4d15d532ed37bf7a42))


### Build System

* **deps:** bump astral-sh/setup-uv from 4 to 7 ([#373](https://github.com/zachowj/hass-node-red/issues/373)) ([644eedb](https://github.com/zachowj/hass-node-red/commit/644eedb2e42fda7a91373ba1cdbde942b25b41db))


### Continuous Integration

* **pre-commit:** pre-commit autoupdate ([#379](https://github.com/zachowj/hass-node-red/issues/379)) ([4653cd7](https://github.com/zachowj/hass-node-red/commit/4653cd703289754d7821d6bac493a7729b21ef0d))
* **pre-commit:** pre-commit autoupdate ([#381](https://github.com/zachowj/hass-node-red/issues/381)) ([8e570b9](https://github.com/zachowj/hass-node-red/commit/8e570b9d22657816ed1ac53eb9c333bbbd2af0ab))


### Miscellaneous Chores

* remove VSCode launch and settings configuration files ([4563bac](https://github.com/zachowj/hass-node-red/commit/4563bacb09062d52389fe3436dab9add16fbd906))
* update pre-commit configuration and add ruff settings ([666854c](https://github.com/zachowj/hass-node-red/commit/666854c54f26925ab595f76609cb3d3da35a29c4))

## [4.1.5](https://github.com/zachowj/hass-node-red/compare/v4.1.4...v4.1.5) (2025-12-08)


### Bug Fixes

* fix hass.config_entries.async_forward_entry_setups warning ([6dab7d4](https://github.com/zachowj/hass-node-red/commit/6dab7d4f25935682f75fe5c1fe458e5f8883e113)), closes [#368](https://github.com/zachowj/hass-node-red/issues/368)


### Code Refactoring

* replace pip with uv for package management and update README instructions ([22c2e5e](https://github.com/zachowj/hass-node-red/commit/22c2e5ec1f44fa6b868c31d47ab98dde144103c3))


### Build System

* update devcontainer configuration and setup script for improved environment setup ([350d179](https://github.com/zachowj/hass-node-red/commit/350d1792d16b2d8ad06366f12557254e93a3fd38))


### Continuous Integration

* update pip install commands to use --system flag for consistency ([1991fa2](https://github.com/zachowj/hass-node-red/commit/1991fa2e883a545123a78e23b1eb45e67ffeb4f7))

## [4.1.4](https://github.com/zachowj/hass-node-red/compare/v4.1.3...v4.1.4) (2025-12-07)


### Bug Fixes

* properly unsubscribe from discovery listeners when the component unloads ([ec149e8](https://github.com/zachowj/hass-node-red/commit/ec149e8e40fd677bea4153b97deef1a4ac9a76f0))


### Documentation

* add Node-RED Companion AI guide with architecture overview and developer workflows ([7065841](https://github.com/zachowj/hass-node-red/commit/7065841268076a892be1e0d1cfa2f19bf1682dd5))


### Code Refactoring

* streamline discovery flow and entity management for Node-RED components ([ec149e8](https://github.com/zachowj/hass-node-red/commit/ec149e8e40fd677bea4153b97deef1a4ac9a76f0)), closes [#333](https://github.com/zachowj/hass-node-red/issues/333) [#331](https://github.com/zachowj/hass-node-red/issues/331)


### Build System

* **deps:** bump actions/checkout from 4 to 5 ([#353](https://github.com/zachowj/hass-node-red/issues/353)) ([ca761bf](https://github.com/zachowj/hass-node-red/commit/ca761bf69a81917bfcaccda926b1284876cd24ac))
* **deps:** bump actions/checkout from 5 to 6 ([#367](https://github.com/zachowj/hass-node-red/issues/367)) ([d025401](https://github.com/zachowj/hass-node-red/commit/d025401d360c03d441b36de778614a1dbe2b0c9b))
* **deps:** bump actions/github-script from 7 to 8 ([#354](https://github.com/zachowj/hass-node-red/issues/354)) ([b61750e](https://github.com/zachowj/hass-node-red/commit/b61750e08f404bf81f0a6d8eaba9edf33845ded4))
* **deps:** bump actions/setup-python from 5 to 6 ([#351](https://github.com/zachowj/hass-node-red/issues/351)) ([e40bcb6](https://github.com/zachowj/hass-node-red/commit/e40bcb6b04bf5d57f717ddd695631036d9e0785d))
* **deps:** bump actions/stale from 9 to 10 ([#352](https://github.com/zachowj/hass-node-red/issues/352)) ([edac0e3](https://github.com/zachowj/hass-node-red/commit/edac0e3d780d6fb9a1f851952e4ed62736b1797d))
* **deps:** bump colorlog from 6.9.0 to 6.10.1 ([#360](https://github.com/zachowj/hass-node-red/issues/360)) ([0c981ed](https://github.com/zachowj/hass-node-red/commit/0c981ed30edbd04e29a012372761c06247de2014))
* **deps:** update pip requirement from &lt;25.1,&gt;=21.0 to &gt;=21.0,&lt;25.3 ([#349](https://github.com/zachowj/hass-node-red/issues/349)) ([82c9213](https://github.com/zachowj/hass-node-red/commit/82c9213059208faa3177b34b627517cb1db1a26d))
* **deps:** update pip requirement from &lt;25.3,&gt;=21.0 to &gt;=21.0,&lt;25.4 ([#363](https://github.com/zachowj/hass-node-red/issues/363)) ([54a0ab6](https://github.com/zachowj/hass-node-red/commit/54a0ab66be875bf84f8ddf087a4ed6f0aff5780c))


### Continuous Integration

* **pre-commit:** pre-commit autoupdate ([#357](https://github.com/zachowj/hass-node-red/issues/357)) ([1cbc447](https://github.com/zachowj/hass-node-red/commit/1cbc4474258ced2be312b58cc5156627480fddcc))
* **pre-commit:** pre-commit autoupdate ([#359](https://github.com/zachowj/hass-node-red/issues/359)) ([c1b9662](https://github.com/zachowj/hass-node-red/commit/c1b966207e3bb5987c70c666071364da0dc85d84))
* **pre-commit:** pre-commit autoupdate ([#362](https://github.com/zachowj/hass-node-red/issues/362)) ([9ce6155](https://github.com/zachowj/hass-node-red/commit/9ce615510a2637b9f662b0095e96457f96882d11))
* **workflows:** add conditional check for beta channel in validation job ([b7e35fa](https://github.com/zachowj/hass-node-red/commit/b7e35facf670b2e6f91ec5c38b379d19e79143d9))
* **workflows:** add phac_version parameter to test jobs and update installation logic ([05f4eea](https://github.com/zachowj/hass-node-red/commit/05f4eea039df505e93d3f63e8fbd7d10b6560803))
* **workflows:** add workflow_call trigger to run_tests.yml ([983b07d](https://github.com/zachowj/hass-node-red/commit/983b07dc2d8eaea42c53d19874e672d96fd30994))
* **workflows:** comment out specific matrix configuration for HA version 2024.5.0 ([8752f8f](https://github.com/zachowj/hass-node-red/commit/8752f8f99182543bad3347c416eb4a8d459fba01))
* **workflows:** refactor pull and push workflows to include tests ([7dde0a5](https://github.com/zachowj/hass-node-red/commit/7dde0a5d9733588eb350d5be73f3a997af68297d))
* **workflows:** simplify validation jobs and reintroduce beta validation ([95ae875](https://github.com/zachowj/hass-node-red/commit/95ae8759eebb87bfe33583b4c0cce94596e4d7ff))
* **workflows:** update PHAC_VERSION installation logic for pytest-homeassistant-custom-component ([9603fe6](https://github.com/zachowj/hass-node-red/commit/9603fe69c6b2ca75a4b6e0613a4d4f1815b76751))


### Miscellaneous Chores

* **scripts:** update file permissions to executable for dev, lint, setup, test, and version scripts ([dbc3e60](https://github.com/zachowj/hass-node-red/commit/dbc3e60ebd16da0f288c906f0a72e579dc8b9778))

## [4.1.3](https://github.com/zachowj/hass-node-red/compare/v4.1.2...v4.1.3) (2025-09-28)


### Bug Fixes

* **sentence:** update trigger registration for compatibility with newer Home Assistant versions ([b167475](https://github.com/zachowj/hass-node-red/commit/b167475442475012bf737a94188f385b72fd8558)), closes [#346](https://github.com/zachowj/hass-node-red/issues/346)
* **websocket:** use call_soon_threadsafe for sending messages in websocket_device_trigger ([680897b](https://github.com/zachowj/hass-node-red/commit/680897b2414490fe522277960f56b8e22cf5f2f7))


### Build System

* **deps:** update pip requirement from &lt;24.4,&gt;=21.0 to &gt;=21.0,&lt;25.1 ([#332](https://github.com/zachowj/hass-node-red/issues/332)) ([18c2cde](https://github.com/zachowj/hass-node-red/commit/18c2cde78ce0de0b1313c382a6a4556b7c542496))


### Continuous Integration

* add workflow to remove 'waiting-for-response' label on author comments and update stale workflow settings ([943d298](https://github.com/zachowj/hass-node-red/commit/943d298a67fb99f3cd8ee665339f1fda90d75039))
* **cron:** add workflow_dispatch trigger and enhance validation steps ([737b0fd](https://github.com/zachowj/hass-node-red/commit/737b0fd33a4a2021d5f4f0fc6a901264ed213f5c))
* **cron:** correct import path for Home Assistant version retrieval ([d1cf490](https://github.com/zachowj/hass-node-red/commit/d1cf4907f25d452fef23119574d8434ea388be5d))
* **pre-commit:** update ruff hook configuration ([1655c4a](https://github.com/zachowj/hass-node-red/commit/1655c4a82c04cd7b11bf94c480319b1b856fe82e))


### Miscellaneous Chores

* **pre-commit:** update dependencies for isort, ruff, bandit, and python-typing-update ([eec2aaf](https://github.com/zachowj/hass-node-red/commit/eec2aaffa65f3bb6538ecab0274bc4f62bb6d8bb))
* **release-please:** add changelog sections for better organization ([e7498fc](https://github.com/zachowj/hass-node-red/commit/e7498fc3b3a4fedd3ddf820393e35ba89708916a))
* **setup.cfg:** remove isort not_skip configuration for __init__.py ([91c21d5](https://github.com/zachowj/hass-node-red/commit/91c21d5af7734233ca36dc135359f57af21f1e81))
* update virtual environment entry to ignore all variations of .venv ([ae1f6d3](https://github.com/zachowj/hass-node-red/commit/ae1f6d3cc07c9cea4d04a63c31ddabdc09efb263))

## [4.1.2](https://github.com/zachowj/hass-node-red/compare/v4.1.1...v4.1.2) (2024-12-15)


### Bug Fixes

* **binary_sensor:** handle LockState import and use fallback for STATE_UNLOCKED ([2413954](https://github.com/zachowj/hass-node-red/commit/2413954fbc426c4fa537d83b6100d342dfeba46f))
* Replace deprecated constant ([5c3e865](https://github.com/zachowj/hass-node-red/commit/5c3e865cb344fb06f5c543886c3e91820ec61177)), closes [#307](https://github.com/zachowj/hass-node-red/issues/307)
* **sentence:** serialize RecognizeResult for JSON compatibility ([f826058](https://github.com/zachowj/hass-node-red/commit/f826058eb43c17f816e8b12670b129d81ca2f8f5)), closes [#327](https://github.com/zachowj/hass-node-red/issues/327)
* **switch:** Remove warning about using incorrect schema for entity service registration ([#312](https://github.com/zachowj/hass-node-red/issues/312)) ([8c93dd4](https://github.com/zachowj/hass-node-red/commit/8c93dd4f2b132f98bb2688867e6f0b6f8eee668e)), closes [#314](https://github.com/zachowj/hass-node-red/issues/314)

## [4.1.1](https://github.com/zachowj/hass-node-red/compare/v4.1.0...v4.1.1) (2024-09-26)


### Bug Fixes

* **sentence:** fix sentence issue in HA 2024.10.x ([8114e1b](https://github.com/zachowj/hass-node-red/commit/8114e1b7d18517f3beaf4d2c6e104b520f4a5394))

## [4.1.0](https://github.com/zachowj/hass-node-red/compare/v4.0.2...v4.1.0) (2024-09-11)


### Features

* **sentence:** add support for custom responses in the Sentence node ([80e1afa](https://github.com/zachowj/hass-node-red/commit/80e1afa00ee95c36016d1bb154a7e858eb546dd3))


### Bug Fixes

* **sentence:** Fix default value for response_type ([314ae11](https://github.com/zachowj/hass-node-red/commit/314ae119da80f10782fe9dcf9074ceb47483d57c))

## [4.0.2](https://github.com/zachowj/hass-node-red/compare/v4.0.1...v4.0.2) (2024-08-16)


### Bug Fixes

* **device:** Convert entity registry id into entity id to fix device action ([78e854a](https://github.com/zachowj/hass-node-red/commit/78e854a088d0b7463ddfce4abee97df6da7f985e))

## [4.0.1](https://github.com/zachowj/hass-node-red/compare/v4.0.0...v4.0.1) (2024-07-07)


### Bug Fixes

* Replace deprecated async_forward_entry_setup function ([89150df](https://github.com/zachowj/hass-node-red/commit/89150dffb1c78b2d9bda01528a0f1edb542e7500))

## [4.0.0](https://github.com/zachowj/hass-node-red/compare/v3.1.7...v4.0.0) (2024-05-02)


### ⚠ BREAKING CHANGES

* **sentence:** Changes made to conversation agent now require Home Assistant 2024.5+ for sentence node to work

### Bug Fixes

* **sentence:** Fix getting default conversation agent ([60e81ce](https://github.com/zachowj/hass-node-red/commit/60e81cea91c100407d0b2caa6b26d7a69a2f4fd0)), closes [#270](https://github.com/zachowj/hass-node-red/issues/270)

## [3.1.7](https://github.com/zachowj/hass-node-red/compare/v3.1.6...v3.1.7) (2024-05-02)


### Bug Fixes

* Replace deprecated HomeAssistantType with HomeAssistant ([#268](https://github.com/zachowj/hass-node-red/issues/268)) ([8730766](https://github.com/zachowj/hass-node-red/commit/873076695d9db24a6688c1a784488c8a1b129664)), closes [#267](https://github.com/zachowj/hass-node-red/issues/267)

## [3.1.6](https://github.com/zachowj/hass-node-red/compare/v3.1.5...v3.1.6) (2024-04-07)


### Bug Fixes

* **webhook:** Fix deprecated has.components.webhook ([24270d7](https://github.com/zachowj/hass-node-red/commit/24270d76122e22f4b1ed191e67e66faa3fd9e47b)), closes [#258](https://github.com/zachowj/hass-node-red/issues/258)

## [3.1.5](https://github.com/zachowj/hass-node-red/compare/v3.1.4...v3.1.5) (2024-04-06)


### Miscellaneous Chores

* release 3.1.5 ([b30c397](https://github.com/zachowj/hass-node-red/commit/b30c3977b372ac6aca5218157c3a9ae3729d3151))

## [3.1.4](https://github.com/zachowj/hass-node-red/compare/v3.1.3...v3.1.4) (2024-04-04)


### Bug Fixes

* **sentence:** Fix to handle sentence trigger signature change ([03d34da](https://github.com/zachowj/hass-node-red/commit/03d34da80d7135ce21f6f93809307be7fff53f13)), closes [#260](https://github.com/zachowj/hass-node-red/issues/260)


### Documentation

* Update README to new location to install integrations ([16b40cd](https://github.com/zachowj/hass-node-red/commit/16b40cda30b0ca11811813e7fc90d57fff431c56))

## [3.1.3](https://github.com/zachowj/hass-node-red/compare/v3.1.2...v3.1.3) (2024-01-05)


### Bug Fixes

* Fix failure during loading due to MQTT init ([#239](https://github.com/zachowj/hass-node-red/issues/239)) ([6302ea6](https://github.com/zachowj/hass-node-red/commit/6302ea688eb28979cc994680359ef25f4c57e62b))

## [3.1.2](https://github.com/zachowj/hass-node-red/compare/v3.1.1...v3.1.2) (2023-12-13)


### Bug Fixes

* **time:** Catch invalid time format ([c071fe0](https://github.com/zachowj/hass-node-red/commit/c071fe05c20833d381eeb42725c2a42b860bed83))

## [3.1.1](https://github.com/zachowj/hass-node-red/compare/v3.1.0...v3.1.1) (2023-11-05)


### Bug Fixes

* **number:** Use correct attr for unit of measurement ([4847f98](https://github.com/zachowj/hass-node-red/commit/4847f98cc728536372279ad503c27a3c519d6bd4))

## [3.1.0](https://github.com/zachowj/hass-node-red/compare/v3.0.1...v3.1.0) (2023-11-05)


### Features

* Slovak translation ([5179512](https://github.com/zachowj/hass-node-red/commit/517951220990cd428fff20662acf994e6288ab40))


### Bug Fixes

* Change sensors with the category config to none ([5607880](https://github.com/zachowj/hass-node-red/commit/56078807990de1879fb526dd9eae026465b8344f)), closes [#225](https://github.com/zachowj/hass-node-red/issues/225)

## [3.0.1](https://github.com/zachowj/hass-node-red/compare/v3.0.0...v3.0.1) (2023-10-02)


### Documentation

* Move service data to translations ([0e126a7](https://github.com/zachowj/hass-node-red/commit/0e126a7e904b9b30cbd442b8794661e2414bafc1))

## [3.0.0](https://github.com/zachowj/hass-node-red/compare/v2.2.0...v3.0.0) (2023-09-26)


### ⚠ BREAKING CHANGES

* The trigger service now only accepts output_path and message and require Home Assistant nodes version 0.57.0+
* Endpoint for device action changed location from nodered/device_action to nodered/device/action It now matches the new device trigger format

### Bug Fixes

* Fix the trigger service schema ([337330e](https://github.com/zachowj/hass-node-red/commit/337330e6420a338a495921a4e2a2c33bf8760291))


### Code Refactoring

* Create a separate endpoint for device triggers ([029f88b](https://github.com/zachowj/hass-node-red/commit/029f88b211b01b415c8894e7374eed7416bf9324))

## [2.2.0](https://github.com/zachowj/hass-node-red/compare/v2.1.1...v2.2.0) (2023-08-09)


### Features

* **sentence:** Allow custom responses ([d3b6ebe](https://github.com/zachowj/hass-node-red/commit/d3b6ebe647f0ad83a83ba33335d35d2fb27f22ed))


### Documentation

* Fix linting in README ([18243f0](https://github.com/zachowj/hass-node-red/commit/18243f07094081eef1585e93f4ca0ab20112e671))

## 2.1.1 (2023-08-02)

## What's Changed
* build(deps): update pip requirement from <23.2,>=21.0 to >=21.0,<23.3 by @dependabot in https://github.com/zachowj/hass-node-red/pull/200


**Full Changelog**: https://github.com/zachowj/hass-node-red/compare/v2.1.0...v2.1.1

## 2.1.0 (2023-07-17)

**Full Changelog**: https://github.com/zachowj/hass-node-red/compare/v2.0.0...v2.1.0

## 2.0.0 (2023-07-13)

**Full Changelog**: https://github.com/zachowj/hass-node-red/compare/v1.6.1...v2.0.0

## 1.6.1 (2023-07-13)

## What's Changed
* Create zh-CN.json by @XuyuEre in https://github.com/zachowj/hass-node-red/pull/193

## New Contributors
* @XuyuEre made their first contribution in https://github.com/zachowj/hass-node-red/pull/193

**Full Changelog**: https://github.com/zachowj/hass-node-red/compare/v1.6.0...v1.6.1

## 1.6.0 (2023-07-12)

**Full Changelog**: https://github.com/zachowj/hass-node-red/compare/v1.5.0...v1.6.0

## 1.5.0 (2023-07-12)

**Full Changelog**: https://github.com/zachowj/hass-node-red/compare/v1.4.0...v1.5.0

## 1.4.0 (2023-07-05)

**Full Changelog**: https://github.com/zachowj/hass-node-red/compare/v1.3.0...v1.4.0

## 1.3.0 (2023-07-03)

## What's Changed
* add pt-pt by @ViPeR5000 in https://github.com/zachowj/hass-node-red/pull/174
* build(deps): bump actions/stale from 7 to 8 by @dependabot in https://github.com/zachowj/hass-node-red/pull/176
* Update README.md by @GeoffState in https://github.com/zachowj/hass-node-red/pull/179

## New Contributors
* @ViPeR5000 made their first contribution in https://github.com/zachowj/hass-node-red/pull/174
* @GeoffState made their first contribution in https://github.com/zachowj/hass-node-red/pull/179

**Full Changelog**: https://github.com/zachowj/hass-node-red/compare/v1.2.0...v1.3.0

### [1.1.2](https://www.github.com/zachowj/hass-node-red/compare/v1.1.1...v1.1.2) (2022-09-30)


### Bug Fixes

* **sensor:** Update state class on new discovery message ([280061b](https://www.github.com/zachowj/hass-node-red/commit/280061b0b43ae490ce0c37ffeec61fb25d7a00f4))

### [1.1.1](https://www.github.com/zachowj/hass-node-red/compare/v1.1.0...v1.1.1) (2022-09-21)


### Bug Fixes

* Return device info ([3a10a71](https://www.github.com/zachowj/hass-node-red/commit/3a10a71a1e4ad98521233ef3504bb879ecd04358))

## [1.1.0](https://www.github.com/zachowj/hass-node-red/compare/v1.0.9...v1.1.0) (2022-09-21)


### Features

* Add websocket command to remove device ([075e0f1](https://www.github.com/zachowj/hass-node-red/commit/075e0f133169ccc3d48a37df904aa0b19e79c3f2))
* Add websocket command to update config dynamically ([075e0f1](https://www.github.com/zachowj/hass-node-red/commit/075e0f133169ccc3d48a37df904aa0b19e79c3f2))


### Bug Fixes

* Fix import that was moved in HA ([abe7411](https://www.github.com/zachowj/hass-node-red/commit/abe741126855800ad61ceaabb7961dd4de482eb9))
* Use the correct Date type for device classes ([2e23897](https://www.github.com/zachowj/hass-node-red/commit/2e238970bc19abffca6ec3da56e47516532a6250))

### [1.0.9](https://www.github.com/zachowj/hass-node-red/compare/v1.0.8...v1.0.9) (2022-07-08)


### Bug Fixes

* Remove domains key from hacs.json ([60e389e](https://www.github.com/zachowj/hass-node-red/commit/60e389ed55d55f84cac3f4dcae535134934a43ea))
* Remove iot_class from hacs.json ([8d7fa98](https://www.github.com/zachowj/hass-node-red/commit/8d7fa980e2a620289b30ea4f12d7526cfa55273d))
* remove update listener on entry unload to avoid multiple listeners ([73dfce5](https://www.github.com/zachowj/hass-node-red/commit/73dfce507ae1ad206ac0bbc8b085d2727263a19c))


### Documentation

* Create French translation. ([#132](https://www.github.com/zachowj/hass-node-red/issues/132)) ([1b1cc39](https://www.github.com/zachowj/hass-node-red/commit/1b1cc39f49837dd91852893a391ef2f5b8d473fe))

### [1.0.8](https://www.github.com/zachowj/hass-node-red/compare/v1.0.7...v1.0.8) (2022-04-15)


### Bug Fixes

* Use enum for device automation type ([205df7b](https://www.github.com/zachowj/hass-node-red/commit/205df7b8aa2a872876ce0557cb3d15abd1a89168))


### Documentation

* Add Swedish translation ([21f1932](https://www.github.com/zachowj/hass-node-red/commit/21f193207b536ebe19b0acc49d311d67d774d6a6))

### [1.0.7](https://www.github.com/zachowj/hass-node-red/compare/v1.0.6...v1.0.7) (2022-04-03)


### Bug Fixes

* Add Companion to component title in config ([7079554](https://www.github.com/zachowj/hass-node-red/commit/70795544538f3f5969f0c6557721bd4562d2cf32))


### Documentation

* Add Brazilian Portuguese Translation ([f91adb8](https://www.github.com/zachowj/hass-node-red/commit/f91adb8aaecdd81221eb8ccf48329235ac103c92))
* Add Danish translations ([#112](https://www.github.com/zachowj/hass-node-red/issues/112)) ([2a11f2e](https://www.github.com/zachowj/hass-node-red/commit/2a11f2e0d96fac862a30be7c8b273f1b1acf53ea))
* Add german translation ([#127](https://www.github.com/zachowj/hass-node-red/issues/127)) ([fcc5a4f](https://www.github.com/zachowj/hass-node-red/commit/fcc5a4f09e7a3831699b2a0da6e7b5fd5f81b3f5))
* Rename Brazilian Portuguese Translation ([#125](https://www.github.com/zachowj/hass-node-red/issues/125)) ([2a6df42](https://www.github.com/zachowj/hass-node-red/commit/2a6df4231abea31547b7951097c5e44cc5c95af7))
* Separate install instructions ([ba49e7a](https://www.github.com/zachowj/hass-node-red/commit/ba49e7ac73ec1d531df82acb8e7dcbd3f908ce14))
* Update install instructions in readme ([#117](https://www.github.com/zachowj/hass-node-red/issues/117)) ([3f9e83b](https://www.github.com/zachowj/hass-node-red/commit/3f9e83bc6584eaf7235ec79241769518aff5d19b))

### [1.0.6](https://www.github.com/zachowj/hass-node-red/compare/v1.0.5...v1.0.6) (2022-01-08)


### Bug Fixes

* Allow binary sensors and sensors to be set to unknown by setting state to null ([ab1d854](https://www.github.com/zachowj/hass-node-red/commit/ab1d854ddf4068c6c12daed3d91140474bb051f5)), closes [#102](https://www.github.com/zachowj/hass-node-red/issues/102)
* **sensor:** Convert sensor native state to a datetime when device class is set to timestamp ([90ed37a](https://www.github.com/zachowj/hass-node-red/commit/90ed37a94a4445e5975b83101d4614f2282184cd)), closes [#103](https://www.github.com/zachowj/hass-node-red/issues/103)

### [1.0.5](https://www.github.com/zachowj/hass-node-red/compare/v1.0.4...v1.0.5) (2022-01-01)


### Bug Fixes

* **button:** Add component type ([6f7bab2](https://www.github.com/zachowj/hass-node-red/commit/6f7bab2ada1b093ad487502282c49fb94d637132))

### [1.0.4](https://www.github.com/zachowj/hass-node-red/compare/v1.0.3...v1.0.4) (2021-12-31)


### Bug Fixes

* Fix unit_of_measurement being overridden in the sensor entity ([5224dc7](https://www.github.com/zachowj/hass-node-red/commit/5224dc7c51bc2b8f888b82ced714650d483cf508))

### [1.0.3](https://www.github.com/zachowj/hass-node-red/compare/v1.0.2...v1.0.3) (2021-12-31)


### Miscellaneous Chores

* Force Release 1.0.3 ([641b5ef](https://www.github.com/zachowj/hass-node-red/commit/641b5ef85ad369c0a01c04e7dc0184518eeb129f))

### [1.0.2](https://www.github.com/zachowj/hass-node-red/compare/v1.0.1...v1.0.2) (2021-12-30)


### Bug Fixes

* Change MRO for sensor so correct unit_of_measurement gets called ([d47d2dc](https://www.github.com/zachowj/hass-node-red/commit/d47d2dc76fd3993751d23a2014e3fe79a2b7824e)), closes [#95](https://www.github.com/zachowj/hass-node-red/issues/95)

### [1.0.1](https://www.github.com/zachowj/hass-node-red/compare/v1.0.0...v1.0.1) (2021-12-26)


### Bug Fixes

* Wait for HA to be in a running state before registering device triggers ([0acacdf](https://www.github.com/zachowj/hass-node-red/commit/0acacdf6fd6d7d25de2a3dadf1b5c7fcb82e4995))

## [1.0.0](https://www.github.com/zachowj/hass-node-red/compare/v0.5.4...v1.0.0) (2021-12-19)


### ⚠ BREAKING CHANGES

* Re-add extra_state_attributes as a property function

### Features

* Add state_class and last_reset to sensor class ([6a288e0](https://www.github.com/zachowj/hass-node-red/commit/6a288e002b915a1e6a704dd6b4999c7bb4a10006)), closes [#78](https://www.github.com/zachowj/hass-node-red/issues/78)
* Added button entity ([0763aec](https://www.github.com/zachowj/hass-node-red/commit/0763aec6d8dbbb31fba785278205cca59c25c101)), closes [#91](https://www.github.com/zachowj/hass-node-red/issues/91)


### Code Refactoring

* Re-add extra_state_attributes as a property function ([541297d](https://www.github.com/zachowj/hass-node-red/commit/541297d8ee6545585c86c05b455a204d3dc30a40))

### [0.5.4](https://www.github.com/zachowj/hass-node-red/compare/v0.5.3...v0.5.4) (2021-12-03)


### Miscellaneous Chores

* release 0.5.4 ([a23b9d6](https://www.github.com/zachowj/hass-node-red/commit/a23b9d6afe8f1fae2a0005eab23f61bc8a7c1702))

### [0.5.3](https://www.github.com/zachowj/hass-node-red/compare/v0.5.2...v0.5.3) (2021-11-30)


### Bug Fixes

* Fix typo in info.md ([19642c2](https://www.github.com/zachowj/hass-node-red/commit/19642c26e1c17fceedb1ab174d95e91fa17e1002)), closes [#76](https://www.github.com/zachowj/hass-node-red/issues/76)
* removed device_state_attributes ([#82](https://www.github.com/zachowj/hass-node-red/issues/82)) ([c5f7e8c](https://www.github.com/zachowj/hass-node-red/commit/c5f7e8cacdbaf3662365437d1068293cae1290da))

### [0.5.2](https://www.github.com/zachowj/hass-node-red/compare/v0.5.0...v0.5.2) (2021-05-03)


### Bug Fixes

* Add iot_class to manifest ([437f807](https://www.github.com/zachowj/hass-node-red/commit/437f807e148534769c8ac76b07542c075a6d26a1))

## [0.5.0](https://www.github.com/zachowj/hass-node-red/compare/v0.4.5...v0.5.0) (2021-04-20)


### Features

* Add device action endpoint and device trigger switch ([b717be9](https://www.github.com/zachowj/hass-node-red/commit/b717be9505c311c8c34dccd2e42d39062a786091))
* **webhook:** send query params to NR ([a17ad73](https://www.github.com/zachowj/hass-node-red/commit/a17ad73a975ba80082e6390d8520e06a0e99c952))


### Documentation

* Add companion to name ([fb971cb](https://www.github.com/zachowj/hass-node-red/commit/fb971cb2df0da65e80ef9cb871c7d6d3bc35d53c))
* Reword webhooks ([d896bc1](https://www.github.com/zachowj/hass-node-red/commit/d896bc1f7dfae37c23a97061ea7e03482bb1b198))
* Update features ([268003d](https://www.github.com/zachowj/hass-node-red/commit/268003d02ee0d138e864b07d02bf4396c6fed217)), closes [#57](https://www.github.com/zachowj/hass-node-red/issues/57)

### [0.4.5](https://www.github.com/zachowj/hass-node-red/compare/v0.4.4...v0.4.5) (2021-03-03)


### Bug Fixes

* Add version to manifest.json ([#56](https://www.github.com/zachowj/hass-node-red/issues/56)) ([94d5ebe](https://www.github.com/zachowj/hass-node-red/commit/94d5ebe3b1295aa568bd894cb3fe3b98cf18e96e))


### Documentation

* Add step about refreshing browser ([d4c24ca](https://www.github.com/zachowj/hass-node-red/commit/d4c24cac8ffdd5ccccffc9d074d87a1bd133e537))
* Update info ([aaa5423](https://www.github.com/zachowj/hass-node-red/commit/aaa54231ea482a8413128add61d79f312934aa1a))
