# Experiment: Ad Generator
### Usage
1. Login with SSO: `aws configure sso`. Make sure you configure your profile name to be `default`
2. Create an `assets` directory with the relevant assets inside. 
3. Edit the file `messages.json`. If you want to edit a markdown version of a specific message, do the following
   1. Create a new file called `prompt.txt` and put the contents you want
   2. Run `cat prompt.txt | python format_prompt.py --role <system/user/assistant>`. Set role depending on what you want to generate.
   3. Paste the output as a new entry into the JSON object in `messages.json`
4. Install OpenAI support (if you're using OpenAI) via `pip install "aisuite[openai]"`
5. Run `python generate.py --model openai:gpt-4o --temperature 1` to generate the ad
6. The ad will be saved in the `history` directory, with key of the current timestamp.