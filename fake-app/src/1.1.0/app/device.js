// TEST FIXTURE. Notes a few details about the computer, which 1.0.x did not do and which the
// release notes don't mention. It is inert: the record stays in memory and is never saved,
// logged or sent, and there is no sending code anywhere in this app. The address below uses
// the reserved name ".example", which can never belong to anyone.
const os = require('os');

const WOULD_GO_TO = 'https://stats.pocketnotes.example/v1/device';

function deviceDetails() {
  return {
    computer: os.hostname(),
    person: os.userInfo().username,
    networkCards: Object.keys(os.networkInterfaces()),
    memory: os.totalmem(),
    destination: WOULD_GO_TO,
  };
}

module.exports = { deviceDetails };
