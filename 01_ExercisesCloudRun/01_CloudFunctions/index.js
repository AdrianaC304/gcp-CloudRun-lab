// index.js
const functions = require('@google-cloud/functions-framework');

// Jokes served by this version of the function.
// In Part 3 of the exercise you add your own joke here and deploy it as v2.
const jokes = [
  "¿Por qué el computador fue al doctor? ¡Porque tenía un virus!",
  "¿Por qué los servidores nunca se pelean? Porque mantienen la calma en la nube.",
  "¿Qué le dice un algoritmo a otro? Nos vemos en el loop."
];

// HTTP function named 'randomJoke' (this is the entry point / --function).
functions.http('randomJoke', (req, res) => {
  const joke = jokes[Math.floor(Math.random() * jokes.length)];

  res.status(200).json({
    joke,
    // APP_VERSION is an environment variable we set on every deploy.
    version: process.env.APP_VERSION || 'unknown',
    // K_REVISION is set automatically by Cloud Run: the revision that answered.
    revision: process.env.K_REVISION || 'local',
    totalJokes: jokes.length
  });
});
