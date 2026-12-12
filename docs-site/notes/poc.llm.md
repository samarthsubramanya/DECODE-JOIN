**In one line:** the first prototype's LLM client. The current pipeline uses only two small helpers from it: `parse_json` and `api_key_from`.

The client the pipeline uses today is `Voyager` in [describe_columns.py](../src/describe_columns.md).

## LLM.__init__
Sets up the prototype's client. Not used by the current pipeline.

## LLM.complete_json
The prototype's version of `Voyager.complete`: ask, cache, log. Not used by the current pipeline.

## LLM._post
Sends the prototype's request, without retries. Not used by the current pipeline.

## parse_json
Reads the LLM's reply as JSON, first removing the code fences models sometimes add around it. Returns nothing if it isn't valid JSON.

## api_key_from
Finds the API key: first in the environment, then in the `.env` file in the repository. Stops with a clear message if it is in neither.
