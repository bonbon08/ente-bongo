# Maintainer: bonbon <https://github.com/bonbon08>
pkgname=ente-bongo
pkgver=1.0.0
pkgrel=2
pkgdesc="Tipp-Ente: a pixel duck that pecks its keyboard on every keypress, like Bongo Cat"
url="https://github.com/bonbon08/ente-bongo"
arch=('any')
license=('MIT')
depends=('python' 'python-gobject' 'python-cairo' 'gtk3')
install=ente-bongo.install
source=('ente.py' 'ente-bongo.desktop' 'ente-bongo.svg' 'LICENSE')
sha256sums=('ed2b072c208cf491d4dd124a88d709bf1f9213566088895cc93b7c15c73b5894'
            '3e1d440fb9e02e967d6dee9af8577c363a4701676f19e9990ddc087da52b2732'
            '734c2dfed1b968e0387aa6b321022c628010d48af51d37cfca01cc305cdaf6cb'
            'c5626d324945c18c2b437e37ed0265fd0c5a9a3d965ebcb7813ef4d07cee1c3b')

package() {
  install -Dm755 ente.py "$pkgdir/usr/bin/ente-bongo"
  install -Dm644 ente-bongo.desktop "$pkgdir/usr/share/applications/ente-bongo.desktop"
  install -Dm644 ente-bongo.desktop "$pkgdir/etc/xdg/autostart/ente-bongo.desktop"
  install -Dm644 ente-bongo.svg "$pkgdir/usr/share/icons/hicolor/scalable/apps/ente-bongo.svg"
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
