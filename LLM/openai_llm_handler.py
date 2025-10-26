import logging
import os
import time

from nltk import sent_tokenize
from rich.console import Console
from openai import OpenAI

from baseHandler import BaseHandler
from LLM.chat import Chat

logger = logging.getLogger(__name__)
console = Console()


class OpenAILLMHandler(BaseHandler):
    """LLM using OpenAI chat.completions."""

    def setup(
        self,
        model_name="gpt-4o-mini",
        api_key=None,
        base_url=None,
        gen_kwargs={},
        stream=False,
        user_role="user",
        chat_size=1,
        init_chat_role="system",
        init_chat_prompt="You are a helpful AI assistant.",
    ):
        self.model_name = model_name
        self.stream = stream
        self.chat = Chat(chat_size)

        if init_chat_role:
            if not init_chat_prompt:
                raise ValueError("An initial prompt is required when setting init_chat_role.")
            self.chat.init_chat({"role": init_chat_role, "content": init_chat_prompt})

        self.user_role = user_role

        if api_key is None:
            api_key = os.getenv("OPENAI_API_KEY")
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.gen_kwargs = gen_kwargs
        self.warmup()

    def warmup(self):
        logger.info(f"Warming up {self.__class__.__name__}")
        start = time.time()
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant"},
                    {"role": "user", "content": "Hello"},
                ],
                stream=self.stream,
                **self.gen_kwargs,
            )
            if self.stream:
                for _ in response:
                    pass
            else:
                _ = response.choices[0].message.content
        except Exception as e:
            logger.warning(f"Warmup failed: {e}")
        logger.info(f"{self.__class__.__name__}: warmed up! time: {(time.time()-start):.3f} s")

    def process(self, prompt):
        logger.debug("Calling OpenAI language model...")
        self.chat.append({"role": self.user_role, "content": prompt})
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": self.user_role, "content": prompt},
                ],
                stream=self.stream,
                **self.gen_kwargs,
            )
            if self.stream:
                generated_text, printable_text = "", ""
                for chunk in response:
                    new_text = chunk.choices[0].delta.content or ""
                    generated_text += new_text
                    printable_text += new_text
                    sentences = sent_tokenize(printable_text)
                    if len(sentences) > 1:
                        yield sentences[0], None
                        printable_text = new_text
                self.chat.append({"role": "assistant", "content": generated_text})
                yield printable_text, None
            else:
                generated_text = response.choices[0].message.content
                console.print(f"[bold green]LLM Output (OpenAI) →[/bold green] {generated_text}")
                self.chat.append({"role": "assistant", "content": generated_text})
                yield generated_text, None
        except Exception as e:
            logger.error(f"Error in OpenAI LLM processing: {e}")
            return


