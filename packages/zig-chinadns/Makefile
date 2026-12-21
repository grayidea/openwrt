include $(TOPDIR)/rules.mk

PKG_NAME:=zig-chinadns
PKG_VERSION:=0.10.1
PKG_RELEASE:=1
PKG_SOURCE:=zig-linux-x86_64-$(PKG_VERSION).tar.xz
PKG_SOURCE_URL:=https://ziglang.org/download/$(PKG_VERSION)
PKG_HASH:=6699f0e7293081b42428f32c9d9c983854094bd15fee5489f12c4cf4518cc380
PKG_LICENSE:=MIT
PKG_LICENSE_FILES:=LICENSE
PKG_HOST_ONLY:=1
HOST_BUILD_DIR:=$(BUILD_DIR_HOST)/zig-linux-x86_64-$(PKG_VERSION)

include $(INCLUDE_DIR)/host-build.mk
include $(INCLUDE_DIR)/package.mk

define Package/zig-chinadns
  SECTION:=lang
  CATEGORY:=Languages
  TITLE:=Pinned Zig bootstrap compiler for ChinaDNS-NG (host only)
  BUILDONLY:=1
endef

define Host/Configure
endef

define Host/Compile
endef

define Host/Install
	$(INSTALL_DIR) $(STAGING_DIR_HOSTPKG)/libexec/zig-chinadns
	$(CP) $(HOST_BUILD_DIR)/. $(STAGING_DIR_HOSTPKG)/libexec/zig-chinadns/
	$(INSTALL_DIR) $(STAGING_DIR_HOSTPKG)/bin
	$(LN) ../libexec/zig-chinadns/zig $(STAGING_DIR_HOSTPKG)/bin/zig-chinadns
endef

$(eval $(call HostBuild))
$(eval $(call BuildPackage,zig-chinadns))
