# The moving 3D scene on the first screen

`hero.js` draws the app's own plan for the sunscreen example with [three.js](https://threejs.org) (MIT licence). The money and views in `PLAN` are typed in from that plan, so update them if the plan changes. A test compares them.

    npm install three@0.188.0 esbuild
    npx esbuild hero/hero.js --bundle --minify --format=esm --outfile=public/hero.js
