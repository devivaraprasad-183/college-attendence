from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


URL = "https://webprosindia.com/vignanit/Default.aspx?ReturnUrl=%2fvignanit%2f"
ATTENDANCE_LINK = 'a.menuLink[href*="StudentAttendance.aspx"]'


class AttendanceError(Exception):
    pass


class LoginError(AttendanceError):
    pass


def scrape_attendance(username: str, password: str) -> list[dict[str, str | int | float]]:
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                page.set_default_timeout(10000)
                page.set_default_navigation_timeout(20000)
                page.goto(URL, wait_until="domcontentloaded")

                if not page.locator("#txtId2").count() or not page.locator("#txtPwd2").count():
                    raise AttendanceError(
                        "The college portal login form changed or is unavailable. "
                        "Open the portal directly and try again later."
                    )

                page.locator("#txtId2").fill(username)
                page.locator("#txtPwd2").press_sequentially(password)
                page.locator("#txtPwd2").blur()
                page.locator("#imgBtn2").click()

                try:
                    page.locator(ATTENDANCE_LINK).wait_for(state="visible", timeout=20000)
                except PlaywrightTimeoutError as error:
                    if page.locator("#txtId2").is_visible():
                        raise LoginError(
                            "The college portal did not accept the login. "
                            "Check your username and password, then try again."
                        ) from error
                    raise AttendanceError(
                        "The portal did not open the student dashboard. "
                        "Sign in to the college portal directly to check your account."
                    ) from error

                page.locator(ATTENDANCE_LINK).click()

                try:
                    page.locator('iframe[name="capIframe"]').wait_for(
                        state="attached",
                        timeout=10000
                    )
                except PlaywrightTimeoutError as error:
                    raise AttendanceError(
                        "You are signed in, but the attendance report frame did not load. "
                        "The portal may be temporarily unavailable."
                    ) from error

                attendance_frame = page.frame(name="capIframe")
                if attendance_frame is None:
                    raise AttendanceError(
                        "You are signed in, but the attendance report could not be opened."
                    )

                try:
                    attendance_frame.wait_for_selector(
                        "#radTillNow, #btnShow",
                        timeout=15000
                    )
                    attendance_frame.locator("#radTillNow").check()
                    attendance_frame.locator("#btnShow").click()
                    attendance_frame.wait_for_selector(
                        "#divReport table.cellBorder",
                        timeout=15000
                    )
                except PlaywrightTimeoutError as error:
                    raise AttendanceError(
                        "The attendance page opened, but the report could not be generated. "
                        "Open Attendance in the college portal and select 'Till now' to check it."
                    ) from error

                rows = attendance_frame.locator(
                    "#divReport table.cellBorder tr"
                ).all()
                attendance_data = []

                for row in rows:
                    cells = row.locator("td").all_inner_texts()
                    if len(cells) < 5:
                        continue

                    subject = cells[1].strip()
                    if not subject or subject.upper() == "TOTAL":
                        continue

                    try:
                        held = int(cells[2].strip().replace(",", ""))
                        attended = int(cells[3].strip().replace(",", ""))
                        percentage = float(
                            cells[4].strip().replace(",", "").removesuffix("%")
                        )
                    except ValueError:
                        continue

                    if held < 0 or attended < 0 or attended > held or not 0 <= percentage <= 100:
                        continue

                    attendance_data.append({
                        "subject": subject,
                        "held": held,
                        "attended": attended,
                        "percentage": percentage
                    })

                if not attendance_data:
                    raise AttendanceError(
                        "The attendance report loaded, but no subject records were found. "
                        "Check the report in the college portal directly."
                    )

                return attendance_data
            finally:
                browser.close()
    except AttendanceError:
        raise
    except PlaywrightTimeoutError as error:
        raise AttendanceError(
            "The college portal took too long to respond. Check your connection and try again."
        ) from error
    except PlaywrightError as error:
        raise AttendanceError(
            "Could not connect to the college portal. Check your connection and try again."
        ) from error
