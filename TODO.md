Find good dictionaries, databases to improve my vector database

- https://www.dmlbs.ox.ac.uk/web/online.html
- http://lexica.linguax.com/forc2.php?searchedLG=A
- https://archive.org/details/3.ACLASSICALANDMEDIEVALLATINDICTIONARYLEWISANDSHORT.VOL.3JPPAG.10091497/page/1478/mode/2up
- https://mdr-maa.org/resource/logeion/
- http://ducange.enc.sorbonne.fr
- https://mlw.badw.de/en/medieval-latin.html


## Deployment (Future)
- [ ] Frontend: Deploy to Vercel (Auto-deploys from `src/frontend` on git push)
- [ ] Backend: Deploy to VPS (e.g., DigitalOcean, Hetzner)
    - [ ] Use Docker Compose on VPS
    - [ ] Configure Watchtower for auto-updates from GHCR
    - [ ] Set up Nginx/Caddy as reverse proxy
    - [ ] Configure SSL (Let's Encrypt)

- when a user delete the uploaded image, we should delete it in our database too
- when user types some prompts into the prompt box in scriptorium, there is a litte thing to ask them whether they wanna save it into PROMPTS
- display the note from llm if any