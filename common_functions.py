# Copyright (c) Praneeth Vadlapati

import os
import time

from dotenv import load_dotenv
from IPython.display import display, Markdown
import openai

def load_env():
	load_dotenv(override=True)  # bypass the cache and reload the variables
load_env()


def display_md(md_text):
	display(Markdown(md_text))

def extract_data(response, tag=None):
	response = str(response).strip()  # create a copy

	if tag:
		open_tag = f'<{tag}>'
		if open_tag not in response:
			raise Exception(f'Tag "{tag}" not found in the response')
		start = response.rfind(open_tag) + len(open_tag)
		
		close_tag = f'</{tag}>'
		if close_tag in response[start:]:
			end = response.find(close_tag, start)
		else:
			end = len(response)
		response = response[start:end].strip()

	if '```csv' in response:
		response = response.replace('```csv', '```').strip()
	if '```' in response:
		response = response.split('```')[1].strip()
	elif '`' in response:
		response = response.split('`')[1].strip()
	return response


model = os.getenv('LM_MODEL')
if model:
	model = model.strip()
else:
	raise Exception('LM_MODEL is not set in the environment variables')

model_large = os.getenv('LM_MODEL_LARGE')
if model_large:
	model_large = model_large.strip()
else:
	raise Exception('LM_MODEL_LARGE is not set in the environment variables')


client = None
client_large = None

def load_client():
	global client, client_large
	if client or client_large:  # if already loaded, and reloading now
		print('Reloading client...')
	load_dotenv(override=True)

	base_url = os.getenv('LM_PROVIDER_BASE_URL', '').strip() or None
	api_key = os.getenv('LM_API_KEY', '').strip() or None
	client = openai.OpenAI(base_url=base_url, api_key=api_key)

	base_url_large = os.getenv('LM_PROVIDER_BASE_URL_LARGE', '').strip() or None
	api_key_large = os.getenv('LM_API_KEY_LARGE', '').strip() or None
	if not api_key_large:
		raise Exception('LM_API_KEY_LARGE is not set in the environment variables')
	client_large = openai.OpenAI(base_url=base_url_large, api_key=api_key_large)


load_client()  # Load client for the first time

def user_message(message, role='user'):
	return { 'role': role, 'content': message }

def system_message(message):
	return user_message(message, 'system')

def print_progress(message):
	if isinstance(message, str):
		message = message.strip()
	if not message:
		return
	if message.endswith(' '):
		message = message[:-1]  # remove trailing space
	print(f'\r{message}', end='', flush=True)


def ask_llm(messages, large_model=False, max_retries=3):
	if isinstance(messages, str):
		messages = [user_message(messages)]

	for _ in range(max_retries):
		response = None
		try:
			response = client.chat.completions.create(messages=messages, model=model)
			response = response.choices[0].message.content
			if response:
				response = response.strip()
			if not response:
				raise Exception('Empty response from the bot')
			return response
		except Exception as e:
			e = str(e)
			if '429' in e or 'Resource has been exhausted' in e:  # Rate limit
				total_wait_time = None
				if 'Please retry after' in e:  # Please retry after X sec
					total_wait_time = e.split('Please retry after')[1].split('sec')[0].strip()
					# print(f'Rate Limit reached. Waiting for {total_wait_time} seconds. ', end='')
					total_wait_time = int(total_wait_time) + 1
				elif 'Please try again in' in e:  # 'Please try again in 23m3s. ...'
					rate_limit_time = e.split('Please try again in')[1].split('.')[0].strip()
					# print(f'Rate Limit reached for {rate_limit_time}. ', end='', flush=True)
	 				# rate_limit_time = '1m20s'
					rate_limit_time_min = 0
					rate_limit_time_sec = 0
					if 'm' in rate_limit_time:
						rate_limit_time_min = rate_limit_time.split('m')[0]
						rate_limit_time = rate_limit_time.split('m')[1]  # get text after 'm'
					if 's' in rate_limit_time:
						rate_limit_time_sec = rate_limit_time.split('s')[0]
					total_wait_time = (int(rate_limit_time_min) * 60) + int(rate_limit_time_sec) + 1
				else:
					total_wait_time = 20
				print_progress(f' Rate Limit Wait {total_wait_time}s ')
				time.sleep(int(total_wait_time))
			elif '503' in e:  # Service Unavailable
				print_progress('Unavailable Wait ')
				time.sleep(15)
			elif e == 'Connection error.':
				print_progress('Server not online ')
			else:
				print_progress(f'Error Retrying ')
	raise Exception(f'No response from the bot after {max_retries} retries')

def ask_large_llm(messages, max_retries=3):
	return ask_llm(messages, large_model=True, max_retries=max_retries)