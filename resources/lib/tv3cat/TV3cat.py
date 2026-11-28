
from collections import defaultdict

from bs4 import BeautifulSoup


from resources.lib.tv3cat import DirAZemisio
from resources.lib.tv3cat import DirAZtots
from resources.lib.tv3cat import Home
from resources.lib.tv3cat.Images import Images
from resources.lib.tv3cat import Sections
from resources.lib.utils import Urls
from resources.lib.utils.Urls import url_base
from resources.lib.video.FolderVideo import FolderVideo
from resources.lib.video.Video import Video
from resources.lib.tv3cat.TV3Strings import TV3Strings
from resources.lib.utils.Utils import *


class TV3cat:
    ITEMS_PAGINA = 18

    def __init__(self, addon_path, addon):
        xbmc.log("plugin.video.3cat classe TV3cat - init() ")
        self.strs = TV3Strings(addon)
        self.images = Images(addon_path)
        self.addon_path = addon_path

    # mode = None
    def listHome(self):
        xbmc.log("plugin.video.3cat classe Tv3cat - listHome() ")

        return Home.getList(self.strs)

    def getJsonDataNextData(self, url):
        link = getHtml(url)

        if link:
            soup = BeautifulSoup(link, "html.parser")

            script_tag = soup.find('script', id='__NEXT_DATA__')
            if script_tag:
                xbmc.log("plugin.video.3cat - found script")

                # Find all items with 'titol' and 'id'
                # Extract the JSON content from the script tag
                json_content = script_tag.string
                # print(json_content)
                # Extract the data from the JSON content
                data = json.loads(json_content)

                # Extract the required information
                return data

        return []

    def findFinalProps(self, data, key, name=None):
        # 3cat pages describe their layout as a tree of components. Their position in the
        # tree changes when 3cat adds or removes blocks, so look the component up instead
        # of using fixed indexes.
        try:
            nodes = list(data['props']['pageProps']['layout']['structure'])
        except (KeyError, TypeError):
            return None

        while nodes:
            node = nodes.pop(0)
            if not isinstance(node, dict):
                continue
            props = node.get('finalProps')
            if isinstance(props, dict) and key in props and (name is None or node.get('name') == name):
                return props
            nodes[0:0] = node.get('children') or []

        return None

    def getTotsProgrames(self):
        data = self.getJsonDataNextData(Urls.url_coleccions)
        if not data:
            return []
        props = self.findFinalProps(data, 'items', 'Az')
        if not props:
            xbmc.log("plugin.video.3cat - catalogue A-Z component not found")
            return []
        return props['items']

    # mode = coleccions
    def listProgrames(self, nomCategoria):
        xbmc.log("plugin.video.3cat - programes per categoria " + nomCategoria)
        lFolderVideos = []
        categories = self.getTotsProgrames()
        for categoria in categories:
            if nomCategoria == categoria['valor']:
                xbmc.log("plugin.video.3cat - Found categoria " + nomCategoria)
                items = categoria['item']
                for item in items:
                    if 'titol' in item and 'id' in item:
                        xbmc.log("plugin.video.3cat - element " + str(item))
                        titol = item['titol']
                        nombonic = item['nombonic']
                        img = self.extractImageIfAvailable(item, "IMG_POSTER")
                        foldVideo = FolderVideo(titol, nombonic, 'getTemporades', img, img)
                        lFolderVideos.append(foldVideo)

                return lFolderVideos

        return lFolderVideos


    def getMovieCategories(self):
        xbmc.log("plugin.video.3cat - get movie categories")
        html = getHtml(Urls.url_pellicules)
        if not html:
            return []
        soup = BeautifulSoup(html, "html.parser")
        folders = []
        seen = set()
        for anchor in soup.find_all('a', href=True):
            href = anchor.get('href', '')
            label = anchor.get_text(" ", strip=True).lstrip("+").strip()
            if '/3cat/coleccio/' not in href or not label or label.lower() in seen:
                continue
            if href.startswith('/'):
                href = 'https://www.3cat.cat' + href
            folders.append(FolderVideo(label, href, 'pellicules_categoria'))
            seen.add(label.lower())
        return folders

    def getMovies(self, section):
        xbmc.log("plugin.video.3cat - get movies " + str(section))
        if section == 'novetats':
            page_url = Urls.url_pellicules_novetats
        elif section == 'cataleg':
            page_url = Urls.url_pellicules_cataleg
        else:
            page_url = section
        data = self.getJsonDataNextData(page_url)
        if not data:
            return []

        videos = []
        seen = set()
        def walk(value):
            if isinstance(value, dict):
                title = value.get('titol') or value.get('title')
                video_id = value.get('id')
                if title and video_id and str(video_id) not in seen:
                    # Ignore non-video containers; movie records expose image or duration metadata.
                    if any(k in value for k in ('durada', 'entradeta', 'imatges', 'descripcio')):
                        seen.add(str(video_id))
                        image = self.extractImageIfAvailable(value, 'IMG_POSTER')
                        if not image:
                            image = self.extractImageIfAvailable(value, 'KEYVIDEO')
                        description = value.get('entradeta') or value.get('descripcio') or value.get('sinopsi') or ''
                        videos.append(Video(title, image or '', image or '', description, video_id,
                                            value.get('durada') or ''))
                for child in value.values():
                    walk(child)
            elif isinstance(value, list):
                for child in value:
                    walk(child)
        walk(data)
        return videos

    # mode = coleccions
    def listColeccions(self):
        xbmc.log("plugin.video.3cat - listColeccions")
        lFolderVideos = []

        for categoria in self.getTotsProgrames():
            nom_categoria = categoria['valor']
            xbmc.log("plugin.video.3cat - Found categoria " + nom_categoria)
            foldVideo = FolderVideo(nom_categoria, nom_categoria, 'getProgrames')
            lFolderVideos.append(foldVideo)

        return lFolderVideos


    # mode = programes
    def dirSections(self):
        return Sections.getList(self.strs)

    # mode = directe
    def listDirecte(self):
        xbmc.log("plugin.video.3cat listDirecte")

        tv3Directe = Video(self.strs.get('tv3'), self.images.thumb_tv3, self.images.thumb_tv3, "TV3", Urls.url_directe_tv3, "")
        c324Directe = Video(self.strs.get('canal324'), self.images.thumb_324, self.images.thumb_324, "324", Urls.url_directe_324, "")
        sx3Directe = Video(self.strs.get('sx3'), self.images.thumb_sx3, self.images.thumb_sx3, "SX3", Urls.url_directe_sx3, "")
        sps3Directe = Video(self.strs.get('esport3'), self.images.thumb_esp3, self.images.thumb_esp3, "E3", Urls.url_directe_esport3, "")
        c33Directe = Video("C33", self.images.thumb_c33, self.images.thumb_c33, "E3", Urls.url_directe_c33, "")

        return [tv3Directe, sx3Directe, c324Directe, sps3Directe, c33Directe]

    #mode getTemporades
    def getListTemporades(self, programaTitol):
        xbmc.log("plugin.video.3cat llista temporades " + programaTitol)
        lFolderVideos = []

        data = self.getJsonDataNextData(Urls.url_capitols.format(programaTitol))
        if not data:
            return []

        # Look for the seasons filter
        props = self.findFinalProps(data, 'isTemporades')
        if not props or not props['isTemporades']:
            return []

        try:
            num_temporades = int(str(props['temporada']).replace('PUTEMP_', ''))
        except (KeyError, ValueError):
            return []

        for i in range(1, num_temporades + 1):
            temporada = f"{self.strs.get('temporada')} {i}"
            foldVideo = FolderVideo(temporada, str(programaTitol) + "_1_" + str(self.ITEMS_PAGINA) + "_" + str(i), 'getlistvideos', '', '')
            lFolderVideos.append(foldVideo)

        return lFolderVideos

    def getProgramaId(self, titolPrograma):
        for url in (Urls.url_base + titolPrograma + '/', Urls.url_capitols.format(titolPrograma)):
            data = self.getJsonDataNextData(url)
            props = self.findFinalProps(data, 'programaId') if data else None
            if props and props['programaId']:
                return props['programaId']

        xbmc.log("plugin.video.3cat - programaId not found for " + str(titolPrograma))
        return None

    def parseListVideosUrl(self, url):
        # url is "<nombonic>" or "<nombonic>_<pagina>_<itemsPagina>[_<temporada>]".
        # Some nombonics contain "_" (e.g. "de_professio_api"), so take the numeric
        # parameters from the end instead of splitting from the start.
        parts = str(url).split('_')
        params = []
        while len(parts) > 1 and len(params) < 3 and parts[-1].isdigit():
            params.insert(0, parts.pop())
        if len(params) < 2:
            parts += params
            params = []

        programaTitol = '_'.join(parts)
        pagina = params[0] if len(params) > 0 else 1
        itemsPagina = params[1] if len(params) > 1 else self.ITEMS_PAGINA
        temporada = params[2] if len(params) > 2 else None
        return programaTitol, pagina, itemsPagina, temporada

    def getProgramaData(self, programaId, pagina, itemsPagina, temporada):
        if temporada:
            apiUrl = Urls.url_api_videos_temporada.format( programaId, pagina, itemsPagina, temporada)
        else:
            apiUrl = Urls.url_api_videos.format(programaId, pagina, itemsPagina)

        with urllib.request.urlopen(apiUrl) as response:
            data = response.read()
            json_data = json.loads(data)
            return [json_data['resposta']['items']['item'], json_data['resposta']['paginacio']]

    # mode = getlistvideos
    def getListVideos(self, url):
        xbmc.log("plugin.video.3cat - get list videos " + str(url))
        programaTitol, pagina, itemsPagina, temporada = self.parseListVideosUrl(url)
        lVideos = []

        programaId = self.getProgramaId(programaTitol)
        if not programaId:
            return lVideos
        (items, paginacio) = self.getProgramaData(programaId, pagina, itemsPagina, temporada)

        for item in items:
            img = self.extractImageIfAvailable(item, "KEYVIDEO")
            video = Video(item['titol'], img, img, item.get('entradeta'), item['id'], item['durada'])
            lVideos.append(video)

        if int(pagina) < int(paginacio['total_pagines']):
            pagSeguent = int(pagina) + 1
            foldVideo = FolderVideo(f"{self.strs.get('seguent')}: {pagSeguent}",
                                    str(programaTitol) + "_" + str(pagSeguent) + "_" + str(itemsPagina)
                                    + ("_" + str(temporada) if temporada else ""), 'getlistvideos','', '')
            lVideos.append(foldVideo)

        return lVideos

    def extractImageIfAvailable(self, item, keyimatge):
        # Extract image links if available
        if 'imatges' in item and isinstance(item['imatges'], list):
            for image in item['imatges']:
                if 'text' in image and image['text'].startswith('http') \
                        and image['rel_name'] == keyimatge:
                    return image['text']

    #mode = cercar
    def search(self):

        keyboard = xbmc.Keyboard('', self.strs.get('cercar'))
        keyboard.doModal()
        if keyboard.isConfirmed() and keyboard.getText():
            search_string = keyboard.getText().replace(" ", "+")
            url = "http://www.ccma.cat/tv3/alacarta/cercador/?items_pagina=15&profile=videos&text=" + search_string

            lVideos = self.getListVideos(url, True)

        return lVideos

