# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

*

### Changed

* Python 3.15 in the continuous integration pipeline
* Releases built on Python 3.15
* Line endings of the files normalized to LF

### Fixed

*

## [1.47.4] - 2026-12-17

### Changed

* Expanded the telemetry guide with the spans, errors, trace context propagation and manual instrumentation

### Fixed

* Names with letters such as ø, è, ñ or ß creating slugs with encoded characters instead of plain letters - [#294](https://github.com/hivesolutions/ustore-neo/issues/294)

## [1.47.3] - 2026-12-09

### Fixed

* Reading the JSON of an HTTP error failing when its body can't be read or is not valid UTF-8, instead of giving no JSON

## [1.47.2] - 2026-12-09

### Changed

* Eager loading of relations for lists of entities with a single query per related model instead of one query per related entity

### Fixed

* Counting entities with a filter failing with the TinyDB adapter
* Filters that accept a list of values matching no entities with the TinyDB adapter

## [1.47.1] - 2026-12-09

### Fixed

* Float fields keeping not a number and infinite values instead of treating them as invalid numbers
* Request values read as floats accepting not a number and infinite values instead of rejecting them as invalid
* Errors for request values that cannot be read as a dictionary naming an internal function instead of the expected type

## [1.47.0] - 2026-12-07

### Added

* OpenTelemetry traces for requests, routes, outbound calls and background work, inactive unless OpenTelemetry is installed - [#50](https://github.com/hivesolutions/appier-extras/issues/50)
* Trace context continued from incoming requests and sent only to the configured hosts in outbound calls - [#50](https://github.com/hivesolutions/appier-extras/issues/50)
* Event triggered in forked child processes, so that parts can restore their state - [#50](https://github.com/hivesolutions/appier-extras/issues/50)
* Setting to start a new trace for every request, ignoring the trace of the caller - [#50](https://github.com/hivesolutions/appier-extras/issues/50)

### Changed

* Failures of background work and scheduler jobs reported to the error handlers, as the request ones already were - [#50](https://github.com/hivesolutions/appier-extras/issues/50)

## [1.46.2] - 2026-11-24

### Fixed

* Embedded images, references to the page and quoted absolute addresses breaking when a stylesheet is inlined in a page

## [1.46.1] - 2026-11-15

### Fixed

* Identifier generation (`DataAdapter._id`) no longer leaks the increment lock, which deadlocked inserts from background threads (e.g. scheduler jobs over the tiny adapter) - [#86](https://github.com/hivesolutions/appier/issues/86)
* Daily, hourly and per minute scheduled work skipping the current slot when started before it - [#88](https://github.com/hivesolutions/appier/issues/88)

## [1.46.0] - 2026-05-31

### Added

* Refresh of import paths so newly installed optional packages become usable without restarting
* Option to disable automatic installation when importing optional dependencies

### Changed

* Honor an explicitly provided user flag when installing packages

## [1.45.4] - 2026-04-29

### Fixed

* Small issue in `VERSION` value in `base.py` that was not being updated in the release process

## [1.45.3] - 2026-04-24

### Fixed

* Preserve reserved kwargs in `build()` calls by sanitizing params after build in API HTTP methods

## [1.45.2] - 2026-04-09

### Fixed

* Small duplicate logging fix

## [1.45.1] - 2026-04-09

### Changed

* New logger naming for the http client

## [1.45.0] - 2026-04-09

### Added

* TID-aware format selection in `_ensure_logger()` via `with_tid` parameter

## [1.44.0] - 2026-04-09

### Added

* UUID-based request ID (rid) for HTTP trace logging
* Request UUID generation in API client methods

### Changed

* Updated logging format strings

## [1.43.2] - 2026-04-09

### Fixed

* Possible None value in HTTP code handling

## [1.43.1] - 2026-04-09

### Fixed

* Get logger retrieval logic

## [1.43.0] - 2026-04-08

### Added

* TRACE logging for HTTP error details in netius and requests resolvers

## [1.42.0] - 2026-04-08

### Added

* TRACE-level logging in HTTP handlers for request diagnostics
* Moved `_ensure_logger()` to `base.py` as a shared utility function

## [1.41.0] - 2026-04-08

### Added

* Ensure `patch_logging()` is called in API `_ensure_logger()` for TRACE support
* Improved `_trace` method with early return and `stacklevel` support

## [1.40.0] - 2026-04-08

### Added

* TRACE-aware logging format in API module's `_ensure_logger()`
* Custom logging support for API classes with configurable level and format

## [1.39.0] - 2026-04-08

### Added

* TRACE_FORMAT for verbose logging at TRACE level

### Fixed

* Import structure in tests
* Issue related to the logging of TRACE level in memory handler

## [1.38.0] - 2026-04-03

### Added

* TRACE log level and `patch_logging()` for fine-grained protocol-level debugging

## [1.37.2] - 2026-03-30

### Fixed

* CI build issue preventing new releases

## [1.37.1] - 2026-03-30

### Fixed

* Added `asyncio.create_task()` fallback to `ensure_future()` for Python < 3.7 compatibility in ASGI start response

## [1.37.0] - 2026-03-30

### Changed

* Replaced `asyncio.ensure_future()` with `asyncio.create_task()` in ASGI start response
* Updated CI workflows to support Python 3.13 and 3.14
* Switched deploy pipeline to use `python -m build` instead of `setup.py sdist bdist_wheel`

## [1.36.0] - 2026-02-25

### Added

* ASGI unit tests covering environ building, body reading, start response, sender, lifespan and invalid scope handling
* Test conftest to exclude ASGI tests on Python < 3.5
* Added typing for the `reload()` method in model stubs
* Support for the `X-Session-Id` header to set the session ID in requests

### Changed

* Avoid re-encoding already encoded byte strings in ASGI response handling

### Fixed

* Handle lifespan startup/shutdown failures by sending `lifespan.startup.failed` and `lifespan.shutdown.failed` events per ASGI spec
* Use latin1 instead of ASCII for query string decoding in ASGI environ builder per PEP 3333

## [1.35.1] - 2026-02-03

### Changed

* Ensures result in ASGI response is a sequence

### Fixed

* String conversion in ASGI response

## [1.35.0] - 2026-01-06

### Added

* Support for `conf_override` context manager in config module for temporarily overriding configuration values

### Changed

* Documented `GeoResolver` class

## [1.34.12] - 2025-09-16

### Added

* Support for the `custom` validation

## [1.34.11] - 2025-09-15

### Added

* Support for the callable filter

## [1.34.10] - 2025-09-13

### Added

* ValidationRules as a new type for the sequence of validation rules

## [1.34.9] - 2025-09-12

### Added

* Support for continuous paging for non "pageable" models

## [1.34.8] - 2025-08-27

### Added

* Support for PyMongo DEBUG mode disable

## [1.34.7] - 2025-08-18

### Changed

* Made `error_handler` and `exception_handler` behave according to the `json` flag so that by default they handle both Web and JSON requests

## [1.34.6] - 2025-02-18

### Added

* Support for the `X-Error-Id` header for tracing purposes
* Support for relative param in redirect, forcing relative redirects

## [1.34.5] - 2024-09-25

### Added

* Support for the `ident()` method in `Model`
* New types for the `model.py` file

## [1.34.4] - 2024-08-29

### Added

* The `version` field to the `info_dict`

## [1.34.3] - 2024-06-03

### Added

* Support for identification and description of Cron Tasks

## [1.34.2] - 2024-06-02

### Fixed

* Double start execution for ASGI applications

## [1.34.1] - 2024-06-02

### Changed

* Improved string representation of `SchedulerTask`

## [1.34.0] - 2024-05-31

### Added

* Support for `save()` and `open()` methods in `File` class

## [1.33.5] - 2024-05-28

### Added

* Support for `LimitedSizeDict` data structure

## [1.33.4] - 2024-05-04

### Fixed

* Comparison support for `SchedulerTask`

## [1.33.3] - 2024-05-01

### Added

* Support for loading of `.env` files in for config

## [1.33.2] - 2024-04-21

### Changed

* Support for direct `html` and `plain` contents sending in `email()`

## [1.33.1] - 2024-01-17

### Fixed

* Small type related fixes

## [1.33.0] - 2024-01-17

### Added

* Support for Cron based scheduling using `SchedulerCron` class - [#65](https://github.com/hivesolutions/appier/issues/65)

### Fixed

* Problems with raw strings and regular expressions, invalid escape sequences - [#63](https://github.com/hivesolutions/appier/issues/63)

## [1.32.0] - 2024-01-17

### Added

* Support for the `reply_to` argument to control the "Reply-To" MIME header
* Support for `return_path` and `priority` email values

## [1.31.5] - 2024-01-04

### Changed

* Changed codebase to be compliant with Black code formatter

### Fixed

* Issue with Pillow and the ANTIALIAS resampling constant

## [1.31.4] - 2023-10-15

### Fixed

* Long term issue with sessions with static value

## [1.31.3] - 2023-10-15

### Fixed

* Python 3.12 support

## [1.31.2] - 2023-06-29

### Fixed

* Issue related to wrong regex option in MongoDB

## [1.31.1] - 2023-05-31

### Fixed

* Issue related to immutable tuple and the `append()` method

## [1.31.0] - 2023-05-30

### Added

* Support for fallback sorting order
* Support for multiple sort elements

## [1.30.1] - 2023-02-08

### Fixed

* Issue with forward headers for the `uvicorn` server, forced wildcard IP validation
* Remove custom event handler method issue with the priority field, which caused an item not found error in `list.remove`

## [1.30.0] - 2022-08-17

### Added

* Improved the `holder.html.tpl` page with more content

### Changed

* Improved the `merge_dict()` operation with the support for callback

## [1.29.1] - 2022-06-25

### Added

* Support for setting prefix in `url_for` avoiding the usage of the request

## [1.29.0] - 2022-06-10

### Added

* Support for `basic_auth()` method that generates a basic authorization string

## [1.28.0] - 2022-05-17

### Added

* Support for the `LOGIN_CONTEXT` configuration value that forces the context used in login redirection

## [1.27.3] - 2022-05-02

### Added

* Support for callable sending of data, allows lazy data retrieval, relevant for ETag validation

## [1.27.2] - 2022-05-01

### Fixed

* Issue related to invalid cache-control policy set for 304 Not Modified requests

## [1.27.1] - 2022-03-09

### Fixed

* Support for Jinja2 > 3.1.x

## [1.27.0] - 2022-03-09

### Added

* Support for find operations in count

### Fixed

* Graph's Dijkstra in case of no available path
* Converts the filters passed before executing the `count` operation

## [1.26.0] - 2022-02-23

### Added

* `Graph` module and dijkstra priority queue implementation

## [1.25.2] - 2021-12-18

### Fixed

* Support for `count_documents` in `PyMongo>=4`

## [1.25.1] - 2021-12-01

### Fixed

* Fix pymongo version parsing for versions without the patch number

## [1.25.0] - 2021-11-08

### Added

* Support for `ValueError` handling in casting `field()` values

## [1.24.0] - 2021-07-07

### Added

* Support for multiple character escaping in `appier.escape`

## [1.23.0] - 2021-07-07

### Added

* Support for `dict` as casting strategy

## [1.22.2] - 2021-06-28

### Fixed

* Error related with unpacking of error handler parameters

## [1.22.1] - 2021-06-28

### Fixed

* `OPTIONS` route issue with non existing priority field

## [1.22.0] - 2021-06-28

### Added

* Support for `priority` field in routes, errors and custom handlers, allows explicit control of handler resolution
