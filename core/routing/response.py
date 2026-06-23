from quart import render_template, render_template_string, jsonify, redirect, send_file, make_response

class Response:
    def __init__(self):
        self.status = 200
        self.headers = {}
        self.cookies = []

    async def render_template(self, template: str, **context):
        return await render_template(template, **context)

    async def render_template_string(self, template: str, **context):
        return await render_template_string(template, **context)

    def render_json(self, data: dict):
        return jsonify(data)

    def redirect(self, location: str):
        return redirect(location)

    async def make_response(self, response):
        return await make_response(response)

    def set_header(self, key: str, value: str):
        self.headers[key] = value

    def set_cookie(self, key: str, value: str, **kwargs):
        self.cookies.append((key, value, kwargs))

    def set_status(self, status: int):
        self.status = status

    async def send_file(self, path: str):
        return await send_file(path)

    def send_data(self, data: str):
        return data

    def send_json(self, data: dict):
        return jsonify(data)

    async def send_response(self, response):
        # make_response can take a string, dictionary, or a response object
        res = await make_response(response)
        res.status_code = self.status
        for key, value in self.headers.items():
            res.headers[key] = value
        for key, value, kwargs in self.cookies:
            res.set_cookie(key, value, **kwargs)
        return res