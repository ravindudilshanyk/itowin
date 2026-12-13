import sys


def selftest() -> int:
    """Used by the build to check that the packaged app has everything it needs."""
    from itowin.core import cable, device, pipeline, share, wifi  # noqa: F401
    from pymobiledevice3.lockdown import create_using_usbmux  # noqa: F401
    from pymobiledevice3.services.afc import AfcService  # noqa: F401
    from pymobiledevice3.usbmux import list_devices  # noqa: F401
    import customtkinter, qrcode  # noqa: F401
    from PIL import ImageTk  # noqa: F401  (needed for the logo and QR code)
    print("selftest ok, HEIC support:", pipeline.HEIC_OK)
    return 0 if pipeline.HEIC_OK else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    from itowin.app import main
    main()
