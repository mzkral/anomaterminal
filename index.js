// Load environment variables (client ID, secret, etc.)
require("dotenv").config();

const express = require("express");
const session = require("express-session");
const passport = require("passport");
const DiscordStrategy = require("passport-discord").Strategy;
const path = require("path");

// Which Discord info we will request from the user
const scopes = ["identify", "guilds"];

// Passport session setup
passport.serializeUser((user, done) => done(null, user));
passport.deserializeUser((obj, done) => done(null, obj));

// Configure the Discord strategy
passport.use(new DiscordStrategy(
  {
    clientID: process.env.DISCORD_CLIENT_ID,
    clientSecret: process.env.DISCORD_CLIENT_SECRET,
    callbackURL: process.env.DISCORD_REDIRECT,
    scope: scopes
  },
  (accessToken, refreshToken, profile, done) => {
    // The profile is the Discord user’s data
    process.nextTick(() => done(null, { accessToken, profile }));
  }
));

const app = express();

// Session middleware — keeps users logged in
app.use(session({
  secret: process.env.SESSION_SECRET || "keyboard cat",
  resave: false,
  saveUninitialized: false
}));

// Initialize passport and session login
app.use(passport.initialize());
app.use(passport.session());

// Routes
app.get("/", (req, res) => {
  res.send('<a href="/login">Login with Discord</a>');
});

// Start Discord login
app.get("/login", passport.authenticate("discord"));

// Callback URL after Discord login
app.get("/callback",
  passport.authenticate("discord", { failureRedirect: "/" }),
  (req, res) => {
    // Successful login → send to chat page
    res.redirect("/chat");
  }
);

// Protected chat page
app.get("/chat", checkAuth, (req, res) => {
  res.sendFile(path.join(__dirname, "public", "chat.html"));
});

// Logout endpoint
app.get("/logout", (req, res) => {
  req.logout(err => {
    if (err) console.error("Logout error:", err);
    res.redirect("/");
  });
});

// Helper function — enforce logging in
function checkAuth(req, res, next) {
  if (req.isAuthenticated()) return next();
  res.redirect("/");
}

// Start server
const PORT = process.env.PORT || 3000;
app.listen(PORT, () =>
  console.log(`🚀 Retro Discord app running at http://localhost:${PORT}`)
);