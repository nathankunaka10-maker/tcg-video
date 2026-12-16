# Uploading to TeePublic (logged-in Chrome)
1. Open https://www.teepublic.com/design/quick_create (it redirects to /designs/<id>/edit).
2. In that tab run, with the folder name of one item from items.json:
   `(()=>{(async()=>{const R='https://raw.githubusercontent.com/nathankunaka10-maker/tcg-video/main/pod/teepublic/';const its=await (await fetch(R+'items.json?x='+Date.now())).json();(0,eval)(await (await fetch(R+'runner.js')).text())(its.find(x=>x.folder=='FOLDER'))})();return 1})()`
3. After about 60 s the tab sits on the public /t-shirt/ page. Up to 4 tabs can run at once.
