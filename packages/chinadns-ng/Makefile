include $(TOPDIR)/rules.mk

PKG_NAME:=chinadns-ng
PKG_VERSION:=2025.08.09
PKG_RELEASE:=1
CHINADNS_COMMIT:=23af4b1b924fd06c67997fe35840ec7f8064ca31
PKG_SOURCE:=$(PKG_NAME)-$(CHINADNS_COMMIT).tar.gz
PKG_SOURCE_URL:=https://codeload.github.com/zfl9/chinadns-ng/tar.gz/$(CHINADNS_COMMIT)?
PKG_HASH:=c5403a9f57acc042eabe1a17a6021ec50a1b9113fbd5802f8ac698a2dbf7ce16
PKG_BUILD_DIR:=$(BUILD_DIR)/$(PKG_NAME)-$(CHINADNS_COMMIT)
PKG_LICENSE:=AGPL-3.0-only
PKG_LICENSE_FILES:=LICENSE
PKG_BUILD_DEPENDS:=zig-chinadns/host
WOLFSSL_VERSION:=5.8.2
WOLFSSL_SOURCE:=chinadns-wolfssl-$(WOLFSSL_VERSION)-stable.tar.gz

include $(INCLUDE_DIR)/package.mk

define Download/chinadns-wolfssl
  FILE:=$(WOLFSSL_SOURCE)
  URL:=https://codeload.github.com/wolfSSL/wolfssl/tar.gz/refs/tags/v$(WOLFSSL_VERSION)-stable?
  HASH:=3ef126e3466e2f8f6ebb62b916a7f8fb26c6709dbdf2b63a167759f2fdb53068
endef
$(eval $(call Download,chinadns-wolfssl))

define Package/chinadns-ng
  SECTION:=net
  CATEGORY:=Network
  SUBMENU:=IP Addresses and Names
  TITLE:=ChinaDNS-NG built from pinned source with DoT and nftset support
  URL:=https://github.com/zfl9/chinadns-ng
  DEPENDS:=@TARGET_x86_64
endef

define Build/Prepare
	$(call Build/Prepare/Default)
	$(INSTALL_DIR) $(PKG_BUILD_DIR)/dep
	$(CP) $(DL_DIR)/$(WOLFSSL_SOURCE) $(PKG_BUILD_DIR)/dep/wolfssl-$(WOLFSSL_VERSION).tar.gz
endef

define Build/Configure
endef

define Build/Compile
	cd $(PKG_BUILD_DIR) && \
		$(STAGING_DIR_HOSTPKG)/bin/zig-chinadns build \
		-Dtarget=x86_64-linux-musl -Dcpu=x86_64 \
		-Dwolfssl -Dwolfssl-noasm -Dname=chinadns-ng
endef

define Package/chinadns-ng/install
	$(INSTALL_DIR) $(1)/usr/bin
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/zig-out/bin/chinadns-ng $(1)/usr/bin/chinadns-ng
endef

$(eval $(call BuildPackage,chinadns-ng))
