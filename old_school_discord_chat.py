import curses
import discord
import asyncio
import requests
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

# Replace with your Discord app details
CLIENT_ID = 'YOUR_CLIENT_ID_HERE'
CLIENT_SECRET = 'YOUR_CLIENT_SECRET_HERE'
REDIRECT_URI = 'http://localhost:5000/callback'
OAUTH_URL = f'https://discord.com/api/oauth2/authorize?client_id={CLIENT_ID}&redirect_uri={REDIRECT_URI}&response_type=code&scope=identify%20guilds'

# Global variables
access_token = None
user_info = None
chat_log_file = 'chat_log.txt'

class OAuthServer(BaseHTTPRequestHandler):
    def do_GET(self):
        global access_token, user_info
        query = parse_qs(urlparse(self.path).query)
        code = query.get('code', [None])[0]
        if code:
            # Exchange code for access token
            data = {
                'client_id': CLIENT_ID,
                'client_secret': CLIENT_SECRET,
                'grant_type': 'authorization_code',
                'code': code,
                'redirect_uri': REDIRECT_URI
            }
            headers = {'Content-Type': 'application/x-www-form-urlencoded'}
            response = requests.post('https://discord.com/api/oauth2/token', data=data, headers=headers)
            if response.status_code == 200:
                access_token = response.json()['access_token']
                # Get user info
                user_response = requests.get('https://discord.com/api/users/@me', headers={'Authorization': f'Bearer {access_token}'})
                user_info = user_response.json()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'Login successful! You can close this window.')
            else:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b'Login failed.')
        else:
            self.send_response(400)
            self.end_headers()

def start_oauth_server():
    server = HTTPServer(('localhost', 5000), OAuthServer)
    server.handle_request()  # Handle one request (the callback)

async def login_via_discord():
    global access_token
    print("Opening browser for Discord login...")
    import webbrowser
    webbrowser.open(OAUTH_URL)
    threading.Thread(target=start_oauth_server).start()
    while access_token is None:
        await asyncio.sleep(1)
    print(f"Logged in as {user_info['username']}#{user_info['discriminator']}")

class OldSchoolClient(discord.Client):
    def __init__(self, stdscr, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.stdscr = stdscr
        self.chat_history = []
        self.current_channel = None
        self.channels = []
        self.input_buffer = ""
        self.log_file = open(chat_log_file, 'a')

    async def on_ready(self):
        global access_token
        print(f'Connected to Discord as {self.user}')
        headers = {'Authorization': f'Bearer {access_token}'}
        guilds_response = requests.get('https://discord.com/api/users/@me/guilds', headers=headers)
        guilds = guilds_response.json()
        
        # Fetch channels from the first guild (simplify; extend for multi-guild)
        guild_id = guilds[0]['id']
        channels_response = requests.get(f'https://discord.com/api/guilds/{guild_id}/channels', headers=headers)
        self.channels = [ch for ch in channels_response.json() if ch['type'] == 0]  # Text channels
        
        self.current_channel = self.channels[0]['id']  # Default to first channel
        self.append_to_chat(f"--- Connected to #{self.channels[0]['name']} ---")
        # Simulate screenshot startup
        self.append_to_chat("ohneo 09:11:31
Dev been cooking again
ATM 09:17:41
...")

    async def on_message(self, message):
        if message.channel.id == int(self.current_channel) and message.author != self.user:
            timestamp = datetime.now().strftime('%H:%M:%S')
            msg = f"{message.author.name} {timestamp}
{message.content}"
            self.append_to_chat(msg)

    def append_to_chat(self, msg):
        self.chat_history.append(msg)
        if len(self.chat_history) > 100:  # Limit history
            self.chat_history.pop(0)
        self.log_file.write(msg + '
')
        self.log_file.flush()

    def draw_interface(self):
        self.stdscr.clear()
        height, width = self.stdscr.getmaxyx()
        
        # Draw chat window (green text)
        for i, line in enumerate(self.chat_history[- (height - 3):]):
            self.stdscr.addstr(i, 0, line[:width-1], curses.color_pair(1))
        
        # Draw input bar
        self.stdscr.addstr(height - 2, 0, "> " + self.input_buffer, curses.color_pair(2))
        
        # Draw channel list sidebar
        sidebar_width = 20
        for i, ch in enumerate(self.channels[:height-3]):
            self.stdscr.addstr(i, width - sidebar_width, f"#{ch['name']}", curses.color_pair(1))
        
        self.stdscr.refresh()

async def main_loop(client, stdscr):
    curses.curs_set(0)  # Hide cursor
    curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)  # Green on black
    curses.init_pair(2, curses.COLOR_WHITE, curses.COLOR_BLACK)  # White input
    
    while True:
        client.draw_interface()
        key = stdscr.getch()
        
        if key == 27:  # ESC to quit
            break
        elif key == curses.KEY_ENTER or key == 10 or key == 13:
            if client.input_buffer.strip():
                channel = client.get_channel(int(client.current_channel))
                await channel.send(client.input_buffer)
                client.append_to_chat(f"{client.user.name} {datetime.now().strftime('%H:%M:%S')}
{client.input_buffer}")
            client.input_buffer = ""
        elif key == curses.KEY_BACKSPACE or key == 127:
            client.input_buffer = client.input_buffer[:-1]
        elif 32 <= key <= 126:  # Printable chars
            client.input_buffer += chr(key)
        elif key == curses.KEY_UP:  # Switch channel up (simplified)
            idx = [ch['id'] for ch in client.channels].index(client.current_channel)
            client.current_channel = client.channels[max(0, idx - 1)]['id']
        elif key == curses.KEY_DOWN:  # Switch channel down
            idx = [ch['id'] for ch in client.channels].index(client.current_channel)
            client.current_channel = client.channels[min(len(client.channels)-1, idx + 1)]['id']

def run_app(stdscr):
    asyncio.run(login_via_discord())
    
    intents = discord.Intents.default()
    intents.message_content = True
    intents.messages = True
    intents.guilds = True
    
    client = OldSchoolClient(stdscr, intents=intents)
    loop = asyncio.get_event_loop()
    loop.run_until_complete(client.start(access_token))  # Use access_token as bot token (limited)

    asyncio.run(main_loop(client, stdscr))

if __name__ == "__main__":
    curses.wrapper(run_app)