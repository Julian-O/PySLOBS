## Progress

This project has now been released. However, the API is very large, and some
parts remain untested.

### Core Infrastructure

The ability to connect to the server, send commands, receive replies and 
subscribe to notifications is all in place.

All of the SlobsServices and Slobs classes have been defined.

All of the Events and Properties have been defined.

All 268 commands that can be called on Classes and Services have been implemented.
However, they have not all been tested.

### Testing

The parts of PySLOBS that don't depend on the live app (the connection
handling, the ini file and the conversion of replies) have offline unit
tests in `tests/unit/`, run with pytest. For the rest:

It is difficult to write meaningful unit tests; the API is incompletely 
defined, and often depends unpredictably on the hardware set up, the
StreamLabs OBS configuration and no doubt the version.

It is necessary to run each server command and manually inspect the
result - this has been dubbed "exercising" rather than "testing" the commands
to emphasize its unsatisfactory nature.

The exercises are divided into four categories:

   * #### Read-Only Exercises
   
   These exercises are pretty safe to run, and generally just display the
   current configuration and usage of StreamLabs OBS.

   * #### UI-Affecting Exercises
   
   These exercises are pretty safe to run, but make temporary changes
   to the display: e.g. opening up dialog boxes or showing test notifications.
   
   * #### Read-Write Exercises
   
   These exercises make changes to the StreamLabs OBS configuration, but
   attempt to restore the settings back to how they were found.
   
   However, if they fail for any reason, it may leave your configuration
   changed. Use a test installation and/or make backups before running. 

   * #### Destructive Exercises
   
   These exercises make permanent changes, including **broadcasting a 
   new stream**.
   
   Ensure you are logged into a test account on your streaming host, or 
   your followers may get very confused when test data is streamed out.
   
 ### Progress Chart
 
 [`COVERAGE.md`](COVERAGE.md) shows which of the API's methods and events
 the exercises call, and in which kind of exercise. It is generated, so
 don't edit it by hand. To update it:

   1. Run exercises with `--record-coverage` on the command line, e.g.
      `python ex_all.py --record-coverage` in `tests/live`. Each run adds
      what it called to `tests/live/coverage.json` (not committed), so
      separate runs build up. Delete that file to start again.
   2. Run `python tests/live/make_coverage.py`. It needs no Streamlabs
      Desktop: it reads the methods from the PySLOBS source and the calls
      from `coverage.json`, and writes `COVERAGE.md`.

 Properties aren't covered: reading one sends no request, so the recorder
 can't see it.