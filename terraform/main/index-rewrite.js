// CloudFront Functions(viewer-request)
//   /services/discord/ → /services/discord/index.html を返す(URL はそのまま)
//   /services/discord  → /services/discord/ へリダイレクト(ページ内の相対リンクがずれないように)
function handler(event) {
  var request = event.request;
  var uri = request.uri;
  if (uri.endsWith("/")) {
    request.uri = uri + "index.html";
    return request;
  }
  if (!uri.split("/").pop().includes(".")) {
    return {
      statusCode: 301,
      statusDescription: "Moved Permanently",
      headers: { location: { value: uri + "/" } },
    };
  }
  return request;
}
