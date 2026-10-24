import {
  IconArrowLeft,
  IconArrowRight,
  IconBook2,
  IconBulb,
  IconCalendarCheck,
  IconChartBar,
  IconChevronRight,
  IconHelpCircle,
  IconLifebuoy,
  IconMessageCircle,
  IconRocket,
  IconRobot,
  IconSearch,
  IconSettings,
  IconShieldCheck,
  IconUsers,
} from "@tabler/icons-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const SECTIONS = [
  {
    id: "getting-started",
    title: "Getting started",
    summary: "Set up your company workspace, WhatsApp, Gmail, team access and first daily workflow.",
    articles: [
      {
        title: "Tenant administrator: complete first-time setup",
        text: "Start here when your company first receives a DigiDARA CRM workspace. Complete these stages in order before inviting staff or sending customer messages.",
        guideSections: [
          {
            title: "1. Complete the Company Profile",
            summary: "Add the correct company identity before employees begin using the CRM.",
            steps: ["Prepare the official company name, logo, business email, phone number, website, city and GST number when applicable.", "Open Settings > Company & Integrations and complete the Company Profile section.", "Save the profile and confirm the company name and logo appear correctly in the workspace.", "Copy the workspace code and store it securely; employees need it when signing in."],
            action: ["Read the Company Profile guide", "/help-center?section=getting-started&article=1"],
          },
          {
            title: "2. Connect WhatsApp Business",
            summary: "Create or prepare the Meta business assets needed for CRM messaging.",
            steps: ["Create a Meta Business Portfolio and a Meta developer app for your company.", "Add the WhatsApp product, create or select a WhatsApp Business Account and verify a business phone number.", "Create a system user access token with the required WhatsApp permissions.", "Enter the four values requested by the CRM and save the integration.", "Send a controlled test before creating templates or campaigns."],
            action: ["Read the WhatsApp setup guide", "/help-center?section=getting-started&article=2"],
          },
          {
            title: "3. Connect the company Gmail account",
            summary: "Create a dedicated sending connection for email and fallback login codes.",
            steps: ["Choose the company Gmail or Google Workspace mailbox that the CRM may send from.", "Turn on Google 2-Step Verification for that account.", "Create a 16-character Google app password for DigiDARA CRM.", "Enter the Gmail address and app password in Settings, then save and test."],
            action: ["Read the Gmail setup guide", "/help-center?section=getting-started&article=3"],
          },
          {
            title: "4. Add branches and departments",
            summary: "Create the organization choices used when employees are added and work is assigned.",
            steps: ["List every office, location or remote-work group your company needs.", "List the departments that describe how employees are organized, such as Sales, Support or Accounts.", "Open Settings > Branches & Departments and add the choices one at a time.", "Check spelling before adding employees because these names appear in employee forms and team organization.", "Keep at least one branch and one department, then assign the correct choices when creating each employee."],
            action: ["Read the Branches & Departments guide", "/help-center?section=getting-started&article=4"],
          },
          {
            title: "5. Customize fields and forms",
            summary: "Make lead forms, table columns, sources and pipeline stages match the company's real process.",
            steps: ["Write down the information staff must collect from every lead before changing the CRM.", "Open Settings > Fields and Forms and review the existing form before creating a new one.", "Add only useful custom fields, choose the correct field type and configure dropdown choices where required.", "Review table columns, lead sources and pipeline stages so staff use consistent choices.", "Preview the form, then select Publish Lead Forms or Publish changes to make the configuration live."],
            action: ["Read the Fields & Forms guide", "/help-center?section=getting-started&article=5"],
          },
          {
            title: "6. Sign in to the correct workspace",
            summary: "Use the workspace details supplied by your company administrator.",
            steps: ["Open the CRM login page and choose Admin Login or Staff Login.", "Enter your company workspace code when requested.", "Enter your registered email or login ID and password, then select Continue securely.", "Complete the one-time verification code if your workspace requires it.", "Confirm that the company name and your profile appear correctly after login."],
            note: "Never share your password or one-time verification code. If the company name is incorrect, log out and ask your administrator for the correct workspace code.",
          },
          {
            title: "7. Check your role and available pages",
            summary: "Your role controls which CRM pages and actions you can use.",
            steps: ["Open the profile menu at the bottom of the sidebar.", "Confirm your role, company and account details.", "Review the pages available in the left navigation.", "If a required page or button is missing, ask your administrator to review your role permissions and subscription plan."],
          },
          {
            title: "8. Review the Dashboard",
            summary: "Use the Dashboard to understand what needs attention first.",
            steps: ["Open Dashboard from the sidebar.", "Review overdue tasks, upcoming follow-ups and recent activity.", "Check lead and customer totals for unexpected changes.", "Open a dashboard card to view the records behind the total.", "Start each working day by resolving overdue and high-priority items."],
            action: ["Open Dashboard", "/dashboard"],
          },
          {
            title: "9. Create or review your first lead",
            summary: "A lead represents a new person or business opportunity.",
            steps: ["Open Leads and search by phone number or email to prevent duplicates.", "Select Add lead and choose the correct form when more than one form is available.", "Enter the required contact details, source, service interest, owner, status and pipeline stage.", "Save the lead and wait for the success message.", "Open the saved record and confirm that the information is accurate."],
            action: ["Open Leads", "/leads"],
          },
          {
            title: "10. Plan the next action",
            summary: "Every customer promise should have an owner and a due date.",
            steps: ["Create a task for the next call, message, document or internal action.", "Assign the responsible employee and select a realistic due date and priority.", "Open Tasks and switch to Calendar for meetings and time-specific commitments.", "Update the task status as work progresses and mark it complete only after the action is finished."],
            action: ["Open Tasks", "/tasks"],
          },
          {
            title: "11. Communicate and record the outcome",
            summary: "Keep customer communication connected to the correct CRM record.",
            steps: ["Confirm the phone number or email address before sending.", "Check that the customer has provided the required communication consent.", "Use Customer Communication or the WhatsApp action from the record.", "Review the final message before sending and check its delivery status afterward.", "Add notes and update the lead stage when the conversation changes the next step."],
          },
          {
            title: "12. Convert qualified work into a customer",
            summary: "Move a lead forward only when the relationship meets your company process.",
            steps: ["Confirm the lead details, owner, service and commercial outcome are complete.", "Update the pipeline stage and status according to your workspace process.", "Convert or move the qualified record to Customers when the action is available.", "Review the new customer record and create the next service or relationship task."],
          },
          {
            title: "13. Follow the daily CRM routine",
            summary: "Consistent updates keep reports, automation and teamwork reliable.",
            steps: ["Begin with Dashboard, notifications and overdue work.", "Update leads immediately after calls, meetings or messages.", "Keep every open task assigned and dated.", "Check delivery failures and automation alerts before resending anything.", "Review Reports regularly and correct the source records when totals look wrong.", "Log out when using a shared computer."],
            action: ["View Reports", "/reports"],
          },
        ],
        note: "DigiDARA CRM is permission-based. A missing page normally means that your role or plan does not include it; it does not mean your company data has been deleted.",
      },
      {
        title: "Company Profile: complete setup guide",
        text: "Complete the company identity first. The saved profile controls the business name, contact information and branding that users see across the CRM.",
        guideSections: [
          {
            title: "1. Collect the correct company information",
            summary: "Use approved business information rather than temporary or personal details.",
            steps: ["Confirm the official company or trading name.", "Prepare the company email, phone number, website and city.", "Keep the GST number ready when it applies to your business.", "Prepare a clear PNG, JPEG or WebP logo that is no larger than 1 MB.", "Choose one administrator who is responsible for keeping these details current."],
          },
          {
            title: "2. Open Company & Integrations",
            summary: "The Company Profile is the first section of the Settings workspace.",
            steps: ["Sign in with an administrator account.", "Select Settings from the left navigation.", "Open the Company & Integrations tab.", "Locate Company Profile before the integration cards."],
            action: ["Open Company Profile", "/settings?tab=integrations"],
          },
          {
            title: "3. Enter the profile details",
            summary: "Complete every field that your company uses.",
            steps: ["Enter the company name exactly as staff should see it.", "Add the business tagline when available.", "Enter the website using the complete address, such as https://example.com.", "Enter the monitored business email and phone number.", "Add the city and GST number where applicable.", "Upload the approved logo and check that it is not cropped or blurry."],
          },
          {
            title: "4. Save and verify the profile",
            summary: "Do not leave the page until the CRM confirms the save.",
            steps: ["Select Save profile.", "Wait for the success notification.", "Refresh once and confirm every value remains correct.", "Check the sidebar and account area for the correct company name and logo.", "Correct any spelling or contact error immediately."],
          },
          {
            title: "5. Protect and share the workspace code",
            summary: "The workspace code helps employees enter the correct company workspace at login.",
            steps: ["Use Copy beside Workspace code.", "Share it only with approved employees through a secure company channel.", "Do not publish it on a website, social media page or public document.", "Employees still require their own active CRM account and credentials; the workspace code alone does not grant access."],
            note: "DigiDARA support will never ask for an employee password, one-time login code, Gmail app password or WhatsApp access token.",
          },
        ],
      },
      {
        title: "WhatsApp Business: Meta setup and CRM connection",
        text: "This guide explains the complete path from a new Meta business setup to a working WhatsApp connection inside DigiDARA CRM. Complete it with a company owner or authorized administrator.",
        guideSections: [
          {
            title: "1. Prepare the business and phone number",
            summary: "Collect the required information before opening Meta's setup screens.",
            steps: ["Use a real Facebook account belonging to the authorized person who will administer the business; do not create a fake shared profile.", "Prepare the legal business name, address, website, business email and registration documents because Meta may request verification.", "Choose a business phone number that can receive an SMS or voice verification call.", "A dedicated number that is not currently registered in WhatsApp is the simplest option.", "If the number is already used in WhatsApp or WhatsApp Business, follow the migration or coexistence option shown by Meta; do not remove the existing account until its chat and backup impact is understood."],
            note: "The phone number entered into Meta is different from the Phone Number ID copied into the CRM. The CRM requires Meta's numeric ID, not the visible phone number.",
          },
          {
            title: "2. Create a Meta Business Portfolio",
            summary: "The Business Portfolio owns the app, WhatsApp account and people who manage them.",
            steps: ["Open Meta Business Suite and sign in.", "Choose Create business portfolio when your company does not already have one.", "Enter the official business name, your name and a monitored company email.", "Confirm the verification email sent by Meta.", "Open Business Settings and confirm that you are listed as an administrator.", "Complete Business Info and start business verification when Meta makes it available or requires it."],
            action: ["Open Meta Business Suite", "https://business.facebook.com/"],
          },
          {
            title: "3. Create the Meta developer app",
            summary: "Create one business app specifically for the CRM WhatsApp connection.",
            steps: ["Open Meta for Developers and sign in with the same authorized Facebook account.", "Complete developer registration if Meta asks for it.", "Select My Apps, then Create App.", "Choose the WhatsApp use case when shown. If Meta instead asks for an app type, choose Other and then Business.", "Enter a clear app name such as Company Name CRM WhatsApp.", "Select the correct Business Portfolio and create the app.", "In App Settings > Basic, copy the App ID for later; do not copy the App Secret into the CRM."],
            action: ["Open Meta App Dashboard", "https://developers.facebook.com/apps/"],
          },
          {
            title: "4. Add WhatsApp and create the business account",
            summary: "Connect the app to the company's WhatsApp Business Account, also called a WABA.",
            steps: ["Inside the app, add or configure the WhatsApp product.", "Choose API Setup or Getting Started.", "Select the correct Business Portfolio.", "Create a new WhatsApp Business Account or select the company's existing account.", "Use Meta's temporary test number first when you want to confirm the setup without contacting real customers.", "Accept the WhatsApp Business terms when the authorized administrator has reviewed them."],
            action: ["Open the official WhatsApp developer hub", "https://whatsappbusiness.com/developers/developer-hub/"],
          },
          {
            title: "5. Add and verify the production phone number",
            summary: "The number becomes the sender customers see in WhatsApp.",
            steps: ["In WhatsApp > API Setup, select Add phone number.", "Enter the customer-facing business display name, category and description accurately.", "Enter the number with the correct country code.", "Choose SMS or voice call and enter the verification code received on that number.", "Set and securely store the six-digit two-step verification PIN when Meta requests it.", "Wait until WhatsApp Manager shows the number as connected before continuing."],
          },
          {
            title: "6. Copy the three Meta IDs",
            summary: "Copy each numeric value from the correct location and label it before leaving Meta.",
            steps: ["WhatsApp Business Account ID: copy the WABA ID shown in WhatsApp > API Setup or WhatsApp Manager.", "Meta App ID: copy the App ID from App Settings > Basic.", "Phone Number ID: select the verified number in WhatsApp > API Setup and copy Phone number ID.", "Keep the values in a temporary private note labelled WABA ID, App ID and Phone Number ID so they cannot be mixed up.", "Do not copy the Business Portfolio ID, visible phone number or App Secret into these CRM fields."],
          },
          {
            title: "7. Create the production system-user access token",
            summary: "Replace the temporary test token with a controlled business token.",
            steps: ["Open Meta Business Settings and select the correct Business Portfolio.", "Go to Users > System users and create an Admin system user named DigiDARA CRM.", "Assign the Meta app to this system user with the access Meta requires to manage the app.", "Assign the WhatsApp Business Account and its phone-number asset with full control needed for messaging and templates.", "Select Generate new token, choose the CRM WhatsApp app and choose the longest expiry Meta permits for your business.", "Enable whatsapp_business_management and whatsapp_business_messaging. Enable business_management only when Meta requires it for the selected business assets.", "Generate the token and copy it immediately because Meta may show it only once."],
            note: "Treat the access token like a password. Never place it in email, chat, screenshots or support tickets. If it is exposed, revoke it in Meta and create a replacement.",
            action: ["Open Meta Business Settings", "https://business.facebook.com/settings/"],
          },
          {
            title: "8. Enter the WhatsApp values in DigiDARA CRM",
            summary: "Save the four Meta values in the matching CRM fields.",
            steps: ["Open Settings > Company & Integrations.", "Find the WhatsApp Business card.", "Paste the WhatsApp Business Account ID into its matching field.", "Paste the Meta App ID into Meta App ID.", "Paste the Phone Number ID—not the visible phone number—into Meta phone number ID.", "Paste the system-user token into Access token.", "Select Save and wait until the WhatsApp status shows connected or configured."],
            action: ["Open WhatsApp Integration", "/settings?tab=integrations#whatsapp-integration"],
          },
          {
            title: "9. Test the connection safely",
            summary: "Prove the connection works before sending campaigns or enabling automation.",
            steps: ["Create or choose a test lead/customer with a phone number you control and the required WhatsApp consent.", "Send one approved test or utility message.", "Confirm that Meta accepts the message and that it arrives on the test phone.", "Check the CRM delivery status and message history.", "If inbound replies or delivery updates do not appear, contact DigiDARA support to verify the deployed webhook; there is no webhook secret field for a tenant to paste into this Settings card."],
          },
          {
            title: "10. Create approved templates before campaigns",
            summary: "Meta must approve templates used for business-initiated campaign messages.",
            steps: ["Open Settings > WhatsApp Templates.", "Choose a ready-made template or create one with a clear purpose and correct category.", "Add example values for every numbered variable.", "Submit the template to Meta and wait for Approved status.", "Send a test with the approved template before using it with a real audience.", "Record marketing consent and honor opt-outs before any promotional send."],
            action: ["Open WhatsApp Templates", "/settings?tab=whatsapp_templates"],
          },
          {
            title: "11. Fix common connection problems",
            summary: "Check the exact field and asset assignments before creating new credentials.",
            steps: ["Invalid token: confirm it is a system-user token for the same app and has not expired or been revoked.", "Phone number not found: confirm the Phone Number ID belongs to the selected WABA and is not the visible number.", "Templates do not load: confirm whatsapp_business_management permission and WABA asset access.", "Messages fail: confirm whatsapp_business_messaging permission, number status, customer consent and approved template status.", "App or WABA missing during token creation: assign both assets to the same system user in the correct Business Portfolio.", "Still blocked: capture the Meta error code and screen name, but hide all tokens and personal customer data before contacting support."],
          },
        ],
        note: "Meta changes dashboard labels and may require additional business verification. Use the equivalent Business Portfolio, WhatsApp, API Setup and System users screens when wording differs.",
      },
      {
        title: "Gmail: app password and CRM connection",
        text: "Connect a company-controlled Gmail or Google Workspace mailbox so DigiDARA CRM can send permitted email. Never use the mailbox's normal Google password in the CRM.",
        guideSections: [
          {
            title: "1. Choose the sending mailbox",
            summary: "Use a monitored company address that recipients will recognize.",
            steps: ["Choose a dedicated address such as sales@company.com or support@company.com.", "Confirm the company controls the account and its recovery email and phone.", "Sign in and send a normal email manually to confirm the mailbox works.", "For Google Workspace, ask the Workspace administrator whether app passwords are permitted for this user."],
          },
          {
            title: "2. Turn on Google 2-Step Verification",
            summary: "Google requires 2-Step Verification before most accounts can create an app password.",
            steps: ["Open the Google Account Security page while signed in to the sending mailbox.", "Under How you sign in to Google, select 2-Step Verification.", "Follow Google's prompts and add a secure second step.", "Add or confirm recovery information and store backup codes securely.", "Return to the Security page and confirm 2-Step Verification is On."],
            action: ["Open Google Account Security", "https://myaccount.google.com/security"],
          },
          {
            title: "3. Create an app password for DigiDARA CRM",
            summary: "An app password is a separate 16-character credential used only by the CRM connection.",
            steps: ["Open Google App Passwords and sign in again if requested.", "Enter a descriptive app name such as DigiDARA CRM.", "Select Create.", "Copy the generated 16-character app password immediately; Google normally shows it only once.", "Store it temporarily in a secure password manager until the CRM save is complete."],
            note: "If App Passwords is missing, the account may use security-key-only 2-Step Verification, Advanced Protection or an organization policy that blocks app passwords. Ask the Google Workspace administrator; do not turn off security controls to bypass the restriction.",
            action: ["Create a Google app password", "https://myaccount.google.com/apppasswords"],
          },
          {
            title: "4. Save Gmail in DigiDARA CRM",
            summary: "Enter only the mailbox address and generated app password.",
            steps: ["Open Settings > Company & Integrations.", "Find the Gmail card.", "Enter the complete Gmail or Google Workspace email address.", "Paste the generated app password into App password.", "Select Save and wait for the Gmail status to show configured.", "The CRM intentionally hides the saved password after configuration."],
            action: ["Open Gmail Integration", "/settings?tab=integrations#gmail-integration"],
          },
          {
            title: "5. Send a controlled test email",
            summary: "Verify the sender, delivery and reply path before staff use it.",
            steps: ["Use a test lead or customer with an email address you control.", "Send a short non-sensitive test message from the CRM.", "Confirm the message arrives and displays the expected From address.", "Reply to the email and confirm the company team knows which inbox receives replies.", "Check Spam when the first message does not appear in Inbox."],
          },
          {
            title: "6. Maintain and troubleshoot Gmail",
            summary: "Google may revoke an app password after security changes.",
            steps: ["Authentication failed: confirm the full Gmail address and use the app password, not the normal account password.", "Password stopped working after changing the Google password: create a new app password and replace it in CRM Settings.", "App Passwords unavailable: ask the Google Workspace administrator to review account policy.", "Email rejected or rate-limited: review the returned Gmail error, recipient address and Google sending limits before retrying.", "Employee leaves or access changes: revoke the old app password, create a replacement under an authorized company account and update the CRM."],
            action: ["Read Google's app-password help", "https://support.google.com/mail/answer/185833"],
          },
        ],
        note: "The Gmail integration belongs to the company workspace. Do not connect a personal employee mailbox that the company cannot recover or audit.",
      },
      {
        title: "Branches & Departments: complete setup guide",
        text: "Set up the company structure before adding employees. A branch identifies where an employee works, while a department identifies the team or business function they belong to.",
        guideSections: [
          {
            title: "1. Understand the difference",
            summary: "Use branches for locations and departments for teams.",
            steps: ["A branch is an office, location or remote-work group, such as Chennai, Madurai, Bengaluru or Remote.", "A department is the team that performs a type of work, such as Sales, Customer Support, Accounts or Operations.", "One branch can contain employees from several departments. For example, the Chennai branch may have both Sales and Support employees.", "Use names that every employee already understands. Avoid internal abbreviations unless the entire company uses them."],
          },
          {
            title: "2. Prepare the company list",
            summary: "Agree on the names before entering them into the CRM.",
            steps: ["Write down every active office or operating location.", "Add Remote as a branch only when the company wants remote employees grouped separately.", "Write down every department that needs separate employee organization or reporting.", "Remove duplicate names and choose one spelling, such as Customer Support instead of mixing Support, Customer Care and CS.", "Ask the company administrator or owner to approve the final list."],
          },
          {
            title: "3. Open Branches & Departments",
            summary: "Only an administrator with Settings access can change these choices.",
            steps: ["Sign in with the tenant administrator account.", "Select Settings in the left navigation.", "Select Branches & Departments from the Settings tabs.", "Confirm that the page shows one Branches section and one Departments section."],
            action: ["Open Branches & Departments", "/settings?tab=employee_setup"],
          },
          {
            title: "4. Add each branch",
            summary: "Enter one office, location or remote-work choice at a time.",
            steps: ["In the Branches section, select the input that shows an example such as Madurai.", "Type the complete branch name and check its spelling.", "Select Add and wait for the name to appear in the list.", "Repeat the same process for every approved branch.", "Review the final list and make sure the same location was not entered twice with different spelling."],
            note: "Use the branch name employees should select on their employee record. Do not enter a complete postal address as the branch name.",
          },
          {
            title: "5. Add each department",
            summary: "Create the teams used to organize CRM employees.",
            steps: ["In the Departments section, select the input that shows an example such as Customer Success.", "Type one approved department name.", "Select Add and wait for it to appear in the list.", "Repeat for Sales, Support, Accounts, Operations or any other real company team.", "Keep the list short and practical; create a new department only when it represents a distinct team."],
          },
          {
            title: "6. Check and correct the choices",
            summary: "Review organization choices before employee accounts are created.",
            steps: ["Read every branch and department name once more.", "If an unused choice is wrong, select its delete icon and confirm the removal.", "The CRM keeps at least one choice, so the final remaining branch or department cannot be deleted.", "Deleting a choice removes it from future employee forms only; existing employee records are not automatically changed.", "If existing employees use an old choice, edit those employee records separately before removing or replacing the choice."],
            note: "There is no rename button. To correct a name, add the correctly spelled choice, update affected employees, and then delete the old choice.",
          },
          {
            title: "7. Assign branches and departments to employees",
            summary: "The setup is complete only after each employee has the correct organization details.",
            steps: ["Open Employees from the left navigation.", "Create a new employee or edit an existing employee.", "Select the employee's real work location in Branch.", "Select the employee's team in Department.", "Choose the correct role and save the employee.", "Repeat for every employee, then verify that team lists and assignments show the expected people."],
            action: ["Open Employees", "/employees"],
          },
          {
            title: "8. Example company setup",
            summary: "Use this example as a guide, then replace it with the company's real structure.",
            steps: ["Branches: Chennai, Madurai and Remote.", "Departments: Sales, Customer Support, Accounts and Operations.", "Example employee: Anitha works from Chennai in Sales.", "Example employee: Ravi works remotely in Customer Support.", "Branch answers where the employee works; department answers what team they work in."],
          },
        ],
        note: "Set up branches and departments before inviting staff. Consistent choices make employee assignment, filtering and reporting easier to understand.",
      },
      {
        title: "Fields & Forms: complete customization guide",
        text: "This beginner-friendly guide explains every part of Fields and Forms, shows a complete example and walks an administrator from planning to a tested lead form. No technical knowledge is required.",
        guideSections: [
          {
            title: "1. First understand the five words on this page",
            summary: "Each Settings tab controls a different part of the lead process.",
            steps: ["Form: the complete page an employee fills in when creating or editing a lead. Example: Course Enquiry.", "Field: one question inside a form. Example: Student name, Phone number or Preferred course.", "Table column: one item shown across the main Leads list. Example: Name, Owner or Pipeline stage.", "Source: where the enquiry came from. Example: Website, WhatsApp, Referral or Walk-in.", "Pipeline stage: the current step in the company's process. Example: New, Contacted, Qualified, Proposal Sent, Won or Lost.", "A form collects information. A table column displays selected information. Sources and pipeline stages help staff classify and track the lead."],
          },
          {
            title: "2. Decide who should make these changes",
            summary: "One responsible administrator should control the final configuration.",
            steps: ["Use a tenant administrator account with permission to update Settings.", "Ask the sales or service manager what employees must collect from customers.", "Ask the reporting owner which details must be visible and filterable.", "Choose a quiet time for publishing when only a few employees are entering leads.", "Tell employees what will change before the new form is published."],
            note: "If buttons are disabled, the signed-in account does not have permission to update Settings. Ask the tenant administrator to review the role instead of sharing an administrator password.",
          },
          {
            title: "3. Prepare the questions on paper first",
            summary: "Do not begin by adding every possible question to the CRM.",
            steps: ["Choose one enquiry type to configure first, such as Course Enquiry, Product Enquiry or Service Enquiry.", "Write the questions an employee normally asks that customer.", "Mark a question Essential only when work cannot continue without its answer.", "Mark a question Optional when it is useful but can be collected later.", "For questions with fixed answers, write the approved choices. Example: Preferred contact method = Phone, WhatsApp or Email.", "Remove repeated questions and avoid collecting sensitive information that the business does not need."],
          },
          {
            title: "4. Follow this complete example: Course Enquiry",
            summary: "Use this sample to understand the finished result before building your own form.",
            steps: ["Form name: Course Enquiry.", "Description: Use this form when a student asks about a course, fees or admission.", "Always collect: Name, Phone, Email, Source, City and Status.", "Add a Dropdown named Preferred course with choices Digital Marketing, UI/UX Design and Data Analytics.", "Add a Dropdown named Learning mode with choices Classroom, Online and Hybrid.", "Add a Currency field named Expected budget.", "Add a Date field named Preferred start date.", "Add a Long text field named Student requirement for special questions or background details.", "Table columns: show Name, Phone, Preferred course, Owner and Pipeline stage.", "Sources: Website, WhatsApp, Instagram, Referral and Walk-in.", "Pipeline: New, Contacted, Counselling Scheduled, Qualified, Admission Confirmed, Won and Lost."],
            note: "This is an example only. Replace the names and choices with the company's real process. Do not copy fields the company will not use.",
          },
          {
            title: "5. Open Fields and Forms and learn the screen",
            summary: "The page has four tabs and three working areas inside Forms & Fields.",
            steps: ["Sign in as the tenant administrator.", "Select Settings in the left navigation.", "Select Fields and Forms.", "At the top, locate Forms & Fields, Table columns, Sources and Pipeline stages.", "Inside Forms & Fields, the left side contains Form types and Available Fields.", "The centre contains the selected form and all fields currently included in it.", "The right side contains Interactive form preview, which shows approximately what employees will fill in.", "At the top and bottom, locate Publish Lead Forms. Changes are not live for employees until they are published."],
            action: ["Open Fields and Forms", "/settings?tab=lead_customization"],
          },
          {
            title: "6. Choose whether to edit a form or create a new form",
            summary: "Use the simplest option that keeps employee work clear.",
            steps: ["Edit an existing form when the enquiry process is mostly the same and only a few questions need changing.", "Create a new form when staff ask a meaningfully different set of questions for another service.", "Example: Product Enquiry and Course Enquiry may need separate forms because product quantity and course start date are different.", "Do not create separate forms only for small choices such as Online or Classroom; use a Dropdown field inside one form.", "Keep the form list short enough that employees can quickly choose the correct form."],
          },
          {
            title: "7. Create a new form step by step",
            summary: "Start with a clear name and a description employees can understand.",
            steps: ["Open Forms & Fields.", "In the box below the Form types list, type the form name. Example: Course Enquiry.", "Select Create form.", "Select the new form from the Form types list if it is not already selected.", "Under Displayed form name, confirm the name employees should see.", "Under Description, write one sentence explaining exactly when to use the form.", "Example description: Use this form for customers asking about courses, fees or admission.", "Review the mandatory fields already placed in the new form before adding anything else."],
            note: "The CRM requires at least one form. Create a replacement before trying to delete the final remaining form.",
          },
          {
            title: "8. Add an existing available field",
            summary: "Available Fields are already known to the CRM but are not yet shown in this form.",
            steps: ["Look under Available Fields on the left.", "Find the field the company needs.", "Select the plus button beside it, or drag it into the centre form area.", "Confirm the field appears in the form and disappears from Available Fields.", "Use the numbered handle or the up and down buttons to move it to the correct position.", "Check the Interactive form preview on the right."],
          },
          {
            title: "9. Choose the correct custom-field type",
            summary: "The field type controls what kind of answer an employee can enter.",
            steps: ["Short text: one brief answer, such as Company name or Registration number.", "Long text: a paragraph or detailed note, such as Customer requirement.", "Number: a count without a currency symbol, such as Number of seats.", "Currency: a money amount, such as Expected budget or Deal value.", "Date: one calendar date, such as Preferred start date.", "Date and time: a date with a specific time, such as Counselling appointment.", "Dropdown: exactly one choice from a prepared list, such as Preferred course.", "Multiple choices: more than one prepared answer, such as Services interested in.", "Checkbox: a checked or unchecked answer, such as Brochure sent.", "Do not use Short text when staff should select from fixed choices; inconsistent spelling makes filtering and reports unreliable."],
          },
          {
            title: "10. Add a new custom field step by step",
            summary: "Create only information the company will actually use.",
            steps: ["Under Available Fields, locate New field name.", "Type a clear question name. Example: Preferred course.", "Open Field type and choose Dropdown for this example.", "Select Add custom field.", "Confirm the field appears in the centre form area.", "Edit Visible label when employees need friendlier wording, such as Which course is the student interested in?", "Enter a Placeholder only when an example helps, such as Select a course.", "Enable Required only if the lead cannot be saved or handled correctly without this answer."],
          },
          {
            title: "11. Add choices to Dropdown or Multiple choices",
            summary: "Prepared choices produce cleaner records and better reports.",
            steps: ["Open the custom Dropdown or Multiple choices field.", "Under Dropdown choices, type the first answer. Example: Digital Marketing.", "Select Add.", "Add the remaining approved answers one at a time.", "Use the up and down buttons to place the most common or most logical answer first.", "Use the delete icon only for an answer the company no longer needs.", "Select Use Yes / No when the only valid choices are Yes and No.", "Check for duplicates such as Online and Online Course before publishing."],
          },
          {
            title: "12. Understand Visible label, Placeholder and Required",
            summary: "These three settings have different purposes.",
            steps: ["Visible label is the question name shown above the input. Example: Preferred course.", "Placeholder is a temporary hint inside an empty input. Example: Select a course. It is not saved as the customer's answer.", "Required means an employee must provide an answer before completing the form.", "Use a short, direct visible label that does not need technical knowledge.", "Use a placeholder only as an example or instruction, never as important information.", "Make Name and primary contact information required according to company policy, but keep non-essential questions optional.", "Test the Required setting in the preview by leaving the field empty."],
          },
          {
            title: "13. Configure More settings in simple language",
            summary: "Open More settings only when the field needs extra behavior.",
            steps: ["Help text: a short explanation shown to the user. Example: Choose the course discussed with the student.", "Section: the heading used to group related questions. Example: Course preference.", "Active: keeps the field available for use. Turn it off only when the business no longer uses the field.", "Show in form: displays the field while an employee creates or edits a lead.", "Show in details: displays the saved answer on the lead details page.", "Table column: allows the field to appear in the main Leads table.", "Allow filtering: lets employees narrow leads using this field.", "Default value: automatically selects or enters an answer for new leads. Leave No default when the employee must make a real choice.", "Use for dashboard category breakdown: groups dashboard data by a single-select dropdown. Enable it only for an important reporting category."],
          },
          {
            title: "14. Show a field only when it is needed",
            summary: "Conditional visibility keeps the form shorter by responding to an earlier answer.",
            steps: ["Create or select the field that should sometimes be hidden. Example: Preferred course.", "Open More settings, then Conditional visibility.", "Under Show when, choose the controlling field. Example: Enquiry type.", "Choose equals.", "Choose or enter the value Education.", "In the Interactive form preview, set Enquiry type to Education and confirm Preferred course appears.", "Change Enquiry type to another value and confirm Preferred course disappears.", "Use not equals when the field should appear for every answer except one, contains when a multi-choice/text answer must contain a value, or is set when any answer is enough."],
            note: "Keep conditions simple. If staff cannot explain why a question appears, remove the condition or add clear help text.",
          },
          {
            title: "15. Arrange, preview and remove fields safely",
            summary: "The form should follow the same order as a natural customer conversation.",
            steps: ["Place Name, Phone and Email near the beginning.", "Place enquiry and requirement questions next.", "Place budget, appointment and follow-up questions after the requirement.", "Drag the numbered handle, or use the up and down buttons, to reorder a field.", "Use the Interactive form preview after every important change.", "Select Remove only when a field should no longer appear in this form.", "Mandatory fields show a Mandatory badge and cannot be removed because CRM features depend on them.", "Existing lead records keep previously saved data when a field is removed from a form."],
          },
          {
            title: "16. Configure the Leads table columns",
            summary: "Show only the information employees need while scanning the Leads list.",
            steps: ["Open Table columns.", "Read each Column label and its Visible checkbox.", "Keep the lead Name visible; the CRM protects this column.", "Enable Visible for daily information such as Phone, Owner, Pipeline stage and Next follow-up.", "Disable Visible for information that makes the table crowded. This hides the column but does not delete saved data.", "Change a Column label only when the new wording is clearer to every employee.", "Use the up and down buttons to move the most useful columns toward the beginning.", "Publish, then open Leads and confirm the table is easy to scan without horizontal clutter."],
          },
          {
            title: "17. Configure lead Sources",
            summary: "Sources tell the company which channels generate enquiries.",
            steps: ["Open Sources.", "In Add a new source, type one real channel such as Instagram and select Add source.", "Use Display name to correct or clarify how a source appears to employees.", "Keep Active checked while employees may select that source.", "Use the up and down controls to place common sources first.", "Keep at least one source in the workspace.", "Before removing a source, check existing leads and reports that use it.", "Tell employees to choose the true source rather than the first source in the list."],
            note: "Good source list: Website, WhatsApp, Instagram, Referral and Walk-in. Poor source list: Online, Internet, Web and Website, because those choices overlap and damage reporting.",
          },
          {
            title: "18. Configure Pipeline stages",
            summary: "The pipeline shows where each lead is between first enquiry and final outcome.",
            steps: ["Open Pipeline stages.", "Write the company's actual process in order before editing.", "Select Add stage and enter one working step, such as Counselling Scheduled or Proposal Sent.", "Select Add to place it in the pipeline.", "Click a stage name to correct its wording.", "Drag a stage or use the up and down controls to put stages in working order.", "Review the Live preview on the right.", "Keep New, Won and Lost; they are protected because reports and automations depend on them.", "When removing another stage, read the warning: leads currently in that stage will move to New.", "Select Publish changes and confirm the status changes from Unpublished changes to All changes published."],
          },
          {
            title: "19. Know what Cancel, Restore and Publish do",
            summary: "These buttons do not have the same effect.",
            steps: ["Cancel discards the current unpublished edits and returns to the last published configuration.", "Publish Lead Forms saves form, field, table-column and source changes for the team.", "Publish changes saves pipeline-stage changes for the team.", "Wait for the success message before closing or refreshing the page.", "Restore All Defaults replaces the workspace customization with the CRM's original default setup.", "Use Restore All Defaults only when the company deliberately wants to remove its custom setup; it is not a normal Cancel button."],
            note: "If you are unsure, select Cancel. Do not select Restore All Defaults simply to leave the page.",
          },
          {
            title: "20. Publish and complete a real test",
            summary: "A successful publish message is not enough; test the employee experience.",
            steps: ["Select Publish Lead Forms or Publish changes, depending on the tab.", "Wait for the success message.", "Open Leads and select Add lead.", "Choose the form you edited.", "Confirm the displayed name and description help the employee choose correctly.", "Check field order, labels, placeholders, dropdown choices and help text.", "Try saving without a required answer and confirm the form asks for it.", "Test every conditional field with an answer that shows it and an answer that hides it.", "Create one clearly named test lead using non-sensitive information.", "Confirm its saved details, source, pipeline stage and visible table columns.", "Delete or retain the test lead according to company policy, then ask one staff member to repeat the test."],
            action: ["Test the published form in Leads", "/leads"],
          },
          {
            title: "21. Change a live form without confusing staff",
            summary: "Small, announced changes are safer than rebuilding everything at once.",
            steps: ["Write down the requested change and the business reason.", "Check whether an existing field can be reused before creating another field.", "Avoid renaming a field to a completely different meaning because old and new answers may then be misunderstood.", "Make one small batch of edits.", "Preview and publish the batch.", "Test one new lead and one existing lead.", "Tell employees what changed, when it becomes active and which form they should use.", "Review records after the first working day to catch incorrect choices early."],
          },
          {
            title: "22. Delete a form only after checking its data",
            summary: "The delete window contains one safe option and one permanent data-deletion option.",
            steps: ["Confirm the form is no longer used and that another form will remain available.", "Select the delete icon beside the form.", "To stop future use while preserving records, leave Also delete the form data unchecked and select Delete form.", "With that safer option, existing leads, table columns and saved values remain available; only the form is hidden from future use.", "Select Also delete the form data only after the company data owner approves permanent deletion.", "That option permanently deletes every lead and associated CRM record created with the form.", "Export or retain records required by company policy before permanent deletion.", "If there is any uncertainty, select Cancel and request a review."],
            note: "Delete form and data cannot be treated as an undoable cleanup action. It is destructive and may not be recoverable.",
          },
          {
            title: "23. Fix common beginner problems",
            summary: "Check these items before reporting that Fields and Forms is not working.",
            steps: ["My changes are missing in Leads: return to Settings and select Publish Lead Forms or Publish changes.", "I cannot edit anything: confirm the account is an administrator with Settings update permission.", "A field is not visible: confirm Active and Show in form are enabled, then check its conditional visibility rule.", "A dropdown is empty: add at least one active choice and publish again.", "The form cannot be deleted: the workspace must keep at least one form, so create another form first.", "A mandatory field cannot be removed: it is protected because core CRM features use it.", "A removed field's old data still exists: removing it from the form does not erase existing lead records.", "A deleted pipeline stage changed leads to New: this is the expected safety behavior shown in the removal warning.", "The table is crowded: hide unnecessary columns; hiding a column does not delete data.", "I made incorrect unpublished edits: select Cancel to return to the last published configuration."],
          },
        ],
        note: "Recommended order for a new tenant: create one form, add only essential fields, configure choices, preview, publish, test with one non-sensitive lead, train one staff member and then build the next form.",
      },
      {
        title: "Tenant, administrator and staff roles",
        text: "A tenant is one company workspace. The tenant administrator controls company setup, employees, permissions, integrations and billing. Staff members work with the pages and actions their assigned role permits.",
        steps: ["Administrator: configure the workspace before inviting the team.", "Manager or custom role: supervise permitted records and team activity.", "Staff: manage assigned leads, customers, tasks and communication.", "Super administrator: manages tenants and platform access; this is not a normal company role."],
      },
      {
        title: "Navigation, search, alerts and account menu",
        text: "The left navigation opens CRM modules. The top search finds supported records. The bell shows notifications. The moon or sun changes theme. Your profile menu contains profile, Settings when permitted, Help, legal policies, support, bug reporting and Log Out.",
        note: "Use Log Out on shared computers. Closing the browser alone may leave the session active.",
      },
      {
        title: "What the common buttons do",
        text: "Buttons use the same meaning across the CRM. Access to a button can still depend on your role.",
        steps: ["Add or Create opens a new blank record; nothing is stored until you save.", "Save applies the current changes. Wait for the success message before leaving the page.", "Edit changes an existing record. Cancel discards the unfinished edit.", "Delete removes the selected item after confirmation; read the confirmation because some deletions can also remove related data.", "Import adds many records from a supported file. Export downloads the permitted records for review or backup.", "Refresh reloads current server data. Restore defaults replaces customization with the original workspace choices.", "Publish makes saved form configuration available to CRM users; saving a draft alone may not change the live form."],
      },
    ],
  },
  {
    id: "daily-work",
    title: "Daily work: dashboard, leads and customers",
    summary: "Capture every opportunity, keep records accurate and move qualified people forward.",
    articles: [
      {
        title: "Dashboard",
        text: "Dashboard is the daily control centre. It summarizes leads, customers, tasks, activity and alerts so users can decide what needs attention first.",
        steps: ["Review overdue tasks and follow-ups first.", "Open a summary card to reach the related records.", "Check recent activity for changes made by the team.", "Use filters or date controls when available before comparing totals."],
      },
      {
        title: "Leads",
        text: "A lead is a person or business that may become a customer. The Leads page is used to create, import, search, filter, assign, qualify and update opportunities.",
        steps: ["Select Add lead and choose the correct form type.", "Enter all required fields; the workspace can add custom fields.", "Choose an accurate source, owner, status and pipeline stage.", "Save the lead, then add notes, tasks and communication as work progresses.", "Use bulk actions carefully and review selected rows before updating or deleting."],
        note: "Search before creating a lead to avoid duplicates. If a form or field is missing, ask an administrator to check Settings > Fields and Forms and publish the latest configuration.",
      },
      {
        title: "Customers",
        text: "Customers are active or converted relationships. Use this page for customer details, ownership, history and ongoing service work rather than unqualified sales opportunities.",
        steps: ["Open a customer to review contact and business details.", "Keep phone, email and assigned employee current.", "Create a task or event for the next commitment.", "Use Customer Communication for messages and Reports for customer-level trends."],
      },
      {
        title: "Search, filters, columns and record actions",
        text: "Search narrows records by supported identifying fields. Filters refine the list by values such as owner, source, stage or status. Table columns control what users see without deleting stored data.",
        steps: ["Clear old filters if an expected record disappears.", "Use Edit to update a record and Save to commit the change.", "Use Cancel to leave without applying an unfinished edit.", "Treat Delete as permanent unless a confirmation explicitly says data will be preserved."],
      },
    ],
  },
  {
    id: "planning",
    title: "Tasks and calendar",
    summary: "Turn every promise into owned, dated work.",
    articles: [
      {
        title: "Tasks",
        text: "Tasks track follow-ups and internal work. A useful task has a clear title, owner, due date, priority and related lead or customer when applicable.",
        steps: ["Create the task from Tasks or from a related record.", "Assign the person responsible and set a realistic due date.", "Update status as work changes.", "Mark Complete only after the action is finished; do not delete completed work simply to clear the list."],
      },
      {
        title: "Calendar view",
        text: "Inside Tasks, switch from List to Calendar to see scheduled meetings, reminders and dated work. Use it to understand workload and avoid missed appointments.",
        steps: ["Choose the required date or view.", "Create the event with time, owner and related record.", "Check the date, time zone and attendee details before saving.", "Update or cancel the event when plans change so the team sees the correct schedule."],
      },
    ],
  },
  {
    id: "communication",
    title: "Customer Communication and WhatsApp",
    summary: "Send messages through configured channels and keep conversations connected to CRM records.",
    articles: [
      {
        title: "Customer communication",
        text: "Customer Communication is used for individual or permitted bulk messages. Select recipients carefully, choose the correct channel and review the final message before sending.",
        steps: ["Confirm the customer has a valid phone number or email.", "Select recipients and the appropriate message method.", "Personalize and preview the content.", "Send, then check delivery or failure status when available."],
        note: "Only contact people who may legally receive the message. Do not include passwords, access tokens or unnecessary sensitive data.",
      },
      {
        title: "WhatsApp messages",
        text: "This page shows WhatsApp conversations, bot activity and available AI summaries by contact. It depends on a working WhatsApp Business integration.",
        steps: ["Open a conversation to read the complete context.", "Check delivery indicators before sending the same message again.", "Use approved templates when WhatsApp requires a template.", "If no conversations load, ask an administrator to verify Company & Integrations."],
      },
      {
        title: "WhatsApp templates",
        text: "Templates are reusable messages reviewed by Meta. Ready-made templates can be adapted, Your Meta templates shows workspace submissions, and Automatic messages connects approved content to CRM automation.",
        steps: ["Finish WhatsApp setup in Company & Integrations.", "Choose a suitable ready-made template or select Create your own.", "Keep variables such as customer name in the correct format and provide valid examples.", "Submit to Meta and wait for approval.", "Use only an approved template in campaigns or automation."],
        note: "A rejected template must be corrected and submitted again. The CRM cannot bypass Meta review or WhatsApp messaging rules.",
      },
    ],
  },
  {
    id: "automation",
    title: "AI, follow-ups, workflows and campaigns",
    summary: "Use automation with clear inputs, approval rules and safety limits.",
    articles: [
      {
        title: "AI chat",
        text: "AI chat answers questions using CRM data the signed-in user is permitted to access. Use precise questions, include a time period and verify important decisions against the source records.",
        steps: ["Ask one clear business question at a time.", "Mention the record type, owner, status or period you mean.", "Open underlying records when an answer affects customers, money or compliance.", "Do not use AI output as the only source for a critical decision."],
      },
      {
        title: "AI follow-ups",
        text: "AI follow-ups help identify and contact leads according to the workspace policy. Users review status and outcomes; administrators configure cadence, working hours, channels, limits and stop conditions.",
        steps: ["Ensure the lead has a valid owner and contact method.", "Confirm the preferred channel integration is configured.", "Review generated content and follow-up state.", "Pause or stop outreach when the customer responds, opts out or no longer qualifies."],
      },
      {
        title: "Workflows",
        text: "A workflow performs actions when defined conditions are met. It is best for repeatable processes such as assignment, task creation, notifications or stage changes.",
        steps: ["Name the workflow after the outcome it produces.", "Choose a narrow trigger and verify every condition.", "Add actions in the intended order.", "Test with a non-critical record before enabling it broadly.", "Review workflow history when an action does not run."],
        note: "Avoid two active workflows that repeatedly update each other. Disable an automation before redesigning its trigger or actions.",
      },
      {
        id: "lead-campaigns",
        title: "Lead Campaigns: complete end-to-end guide",
        text: "Lead Campaigns send planned WhatsApp outreach to an eligible lead audience. Follow these sections in order to configure delivery, create and submit a Meta template, choose content and recipients, test the message, launch safely and monitor every recipient.",
        guideSections: [
          {
            title: "1. Connect your WhatsApp Business account",
            summary: "Campaign sending needs valid Meta credentials for this workspace.",
            steps: ["Open Settings > Company & Integrations.", "Enter the WhatsApp Business Account ID, Meta phone number ID and permanent access token.", "Save the configuration, return to Lead Campaigns and confirm the setup card says WhatsApp connected."],
            action: ["Configure WhatsApp", "/settings?tab=integrations#whatsapp-integration"],
          },
          {
            title: "2. Create the message template",
            summary: "Start with a ready-made message or create content for your exact campaign.",
            steps: ["Open Settings > WhatsApp Templates and choose a ready-made template, or select Create your own.", "Use a lowercase template name with numbers or underscores, then choose Marketing or Utility and a language.", "Write the message body with numbered variables in order, such as {{1}}, {{2}} and {{3}}.", "Provide a realistic example for every variable. You may also add an image header, footer and up to three buttons."],
            action: ["Open WhatsApp Templates", "/settings?tab=whatsapp_templates"],
          },
          {
            title: "3. Submit the template to Meta",
            summary: "Meta reviews the template name, category, content, examples and optional media.",
            steps: ["Review the phone preview and confirm every example value is correct.", "Select Submit to Meta. The submission appears under Your Meta templates.", "Use Sync Meta to refresh its status. A Pending template cannot be used in a live campaign.", "If Meta rejects it, read the rejection reason, revise the content and resubmit."],
            note: "Approval is controlled by Meta. The CRM cannot make a pending or rejected template available for campaign sending.",
          },
          {
            title: "4. Choose an eligible audience",
            summary: "Select the intended leads and review which records the CRM excludes.",
            steps: ["Choose All Leads, Hot Leads, Warm Leads, Cold Leads or Custom Filters.", "For a custom audience, filter by status, source, service, destination, city, owner, branch or created date.", "Review Selected, Eligible and Skipped totals before continuing.", "The CRM excludes recipients with invalid contact data, missing consent, an opt-out or a duplicate phone number."],
          },
          {
            title: "5. Choose the approved template and content",
            summary: "Only campaign-eligible templates with an Approved status can be selected.",
            steps: ["Search templates by name or message, or filter by category, language and image requirement.", "Choose the approved template whose purpose matches your audience.", "Map each numbered variable to the correct CRM field, such as name, service, company or a custom field.", "If the approved template uses an image header, upload the actual campaign image before review."],
          },
          {
            title: "6. Preview and send a test",
            summary: "Verify the completed message before it reaches the full audience.",
            steps: ["Check the WhatsApp preview after variables and media are filled.", "Enter a test recipient with the correct country code and select Send test message.", "Confirm the wording, variable values, image, footer and buttons on the receiving phone.", "Correct the source CRM data or choose another template if the preview is inaccurate."],
          },
          {
            title: "7. Save, schedule or launch",
            summary: "Name the campaign clearly and complete the final compliance check.",
            steps: ["Review the audience, eligible count, skipped count, template, language, category and header.", "Select the consent confirmation only after verifying that the recipients are eligible.", "Use Save Draft to finish later, Schedule campaign for a future time, or Launch campaign to queue it now.", "If the page responds slowly, refresh Campaign Analytics before trying again so you do not create duplicates."],
            action: ["Open Lead Campaigns", "/campaigns"],
          },
          {
            title: "8. Monitor delivery and control the campaign",
            summary: "Use real recipient events to understand what happened after launch.",
            steps: ["Sent means Meta accepted the send; Delivered means it reached the device; Read means the recipient opened it.", "Open the campaign to inspect recipient-level status and failure information.", "Pause or resume an active campaign, cancel one that should stop and export results when required.", "Use Refresh to retrieve the latest campaign and delivery totals."],
          },
        ],
        troubleshooting: [
          ["No approved templates", "Open WhatsApp Templates, select Sync Meta and check whether the template is Pending or Rejected."],
          ["Recipients are skipped", "Check phone format, marketing consent, WhatsApp opt-in, opt-out state and duplicate records."],
          ["Variables look incorrect", "Return to Prepare message and map every template variable to the correct CRM field."],
          ["Campaign cannot launch", "Confirm WhatsApp is connected, the template is approved, required media exists and consent confirmation is selected."],
          ["Delivery is not updating", "Refresh Campaign Analytics, then verify recipient details before attempting another send."],
        ],
      },
    ],
  },
  {
    id: "team-reports",
    title: "Reports, employees and organization",
    summary: "Measure work accurately and give each team member the correct access.",
    articles: [
      {
        title: "Reports",
        text: "Reports summarize conversion, demand, sources and team activity from saved CRM records. Report totals are only as accurate as the underlying dates, stages, owners and statuses.",
        steps: ["Select the intended report and date range.", "Apply the same filters when comparing two periods.", "Investigate unexpected totals by opening the source records.", "Correct the record data rather than manually changing a report result."],
      },
      {
        title: "Employees",
        text: "Employees controls team accounts, assignments and role membership. Administrators can add staff, choose branch and department, activate or deactivate access and assign an appropriate role.",
        steps: ["Create an employee with a unique, correct email or login ID.", "Assign the correct branch, department and role.", "Send the workspace code and sign-in instructions securely.", "Deactivate former employees promptly and reassign their open work."],
      },
      {
        title: "Roles and permissions",
        text: "Permissions decide which pages a role can view and which actions it can create, update, delete or manage. Changes affect every active employee assigned to that role.",
        steps: ["Start with the minimum access needed for the job.", "Enable page access before enabling actions on that page.", "Reserve employee, permission, integration and billing management for trusted administrators.", "Test the role with a suitable staff account after saving."],
      },
    ],
  },
  {
    id: "settings",
    title: "Settings: complete guide",
    summary: "Configure company identity, integrations, forms, organization, automation, access and billing.",
    articles: [
      {
        title: "Company Profile",
        text: "Company Profile stores the identity used throughout the CRM and in reports. Workspace code identifies the tenant at sign-in and is managed by the server.",
        steps: ["Enter company name, tagline, website, email, phone, city and GST number where applicable.", "Upload a PNG, JPEG or WebP logo no larger than 1 MB.", "Select Save profile and wait for confirmation.", "Use Copy beside Workspace code when securely sharing sign-in details with staff."],
        note: "Do not publish the workspace code publicly. Removing a logo changes branding but does not remove the company workspace.",
      },
      {
        title: "Company & Integrations",
        text: "This tab combines company identity with workspace-wide delivery channels. These integrations should normally be configured once by an administrator.",
        steps: ["WhatsApp: enter the Business Account ID, App ID, Phone Number ID and current access token.", "Gmail: enter the sending address and an app password, not the normal mailbox password.", "Google Reviews: add the correct public review URL.", "Incoming webhook: copy the workspace URL and credentials into the trusted source that will create leads.", "Save each integration separately and confirm its badge changes to Configured."],
        note: "Never paste API tokens into notes, chat, screenshots or support messages. Replace a compromised token immediately.",
      },
      {
        title: "Connected Products: Voice AI and Automation",
        text: "Connected Products is a separate CRM page for linking DigiDARA Voice AI or Automation workspaces. It explains each product and keeps the single-use connection-code workflow away from general company settings.",
        steps: ["Open Connected Products from the Administration section of the sidebar.", "Review what Voice AI does and which information returns to CRM.", "At the bottom of the page, select Generate connect code for the intended product.", "Copy the single-use code and paste it only into that product's DigiDARA CRM connection screen.", "Return to CRM, refresh the connection status, then open Leads and use the matching Sync action.", "Disconnect a product only when its leads should stop synchronizing."],
        note: "The code expires and can be used only once. Only an administrator with Settings permission can generate or disconnect a product connection.",
        action: ["Open Connected Products", "/connected-products"],
      },
      {
        title: "Branches & Departments",
        text: "Branches represent locations or operating units. Departments represent functional teams. These values appear when administrators create or edit employees and help organize assignments and reporting.",
        steps: ["Add a clear, unique name.", "Save it before assigning employees.", "Update employee assignments when the organization changes.", "Before deleting an option, confirm no active employee still depends on it."],
      },
      {
        title: "Fields and Forms overview",
        text: "Fields define the information stored for a lead. Forms decide which fields appear during data entry. Table columns control list display, Sources record origin, and Pipeline stages record progress.",
        steps: ["Open Forms & Fields and select or create a form type.", "Give the form a name and a description explaining when staff should use it.", "Drag available fields into the form or use the add control.", "Reorder fields, set visible labels and placeholders, and mark optional fields as required when appropriate.", "Review the interactive preview, then select Publish lead forms."],
        note: "The seven core mandatory columns are preserved in newly created forms. They protect the minimum information required by CRM records and cannot be removed like optional fields.",
      },
      {
        title: "Deleting a form safely",
        text: "Deleting a form definition and deleting its saved record data are different operations. The confirmation dialog explains both choices so data is not removed accidentally.",
        steps: ["Select the delete icon beside the form.", "Leave the data checkbox clear to delete only the form while preserving its table and saved data.", "Select the checkbox only when you intentionally want to delete both the form and its associated data.", "Confirm the deletion, publish if requested, then refresh to verify the form does not return."],
        note: "Deleting form and data is permanent. Export or back up required records first.",
      },
      {
        title: "Table columns, sources and pipeline stages",
        text: "Table columns choose the information visible in CRM lists. Sources identify where opportunities came from. Pipeline stages describe the current step toward conversion.",
        steps: ["Use stable, understandable names that all staff recognize.", "Do not create duplicate choices with different spelling.", "Before removing a source or stage, decide how existing records should be classified.", "Publish changes and verify them in Leads."],
      },
      {
        id: "ai-followup-policy",
        title: "AI Follow-up Policy",
        text: "This policy controls automatic outreach at the workspace level: lead-temperature cadence, local business hours, working days, maximum attempts, no-response limits, delivery channel and AI model.",
        steps: ["Choose conservative intervals for hot, warm and cold leads.", "Set the correct local operating window and working days.", "Set maximum follow-ups and stop-after-no-response safeguards.", "Choose only a configured delivery channel.", "Save policy, then monitor initial results before expanding use."],
      },
      {
        title: "Plan & Billing",
        text: "Plan & Billing shows the current subscription, included users, feature limits, extra-user pricing and secure payment options. Only authorized administrators should make billing changes.",
        steps: ["Compare included pages, automation limits and user seats.", "Choose an upgrade only after confirming the workspace requirement.", "Use the secure payment action; do not send card data to support.", "After payment, refresh the page and confirm the plan and limits have updated."],
      },
    ],
  },
  {
    id: "troubleshooting",
    title: "Troubleshooting and support",
    summary: "Resolve common problems safely before reporting a bug.",
    articles: [
      {
        title: "A page, button or record is missing",
        text: "Most visibility problems are caused by filters, permissions, plan access or unpublished configuration.",
        steps: ["Clear search and filters and reload the page once.", "Confirm you are signed into the correct workspace.", "Ask an administrator to check your role's page and action permissions.", "Check whether the feature belongs to the current subscription plan.", "For fields or forms, confirm the administrator selected Publish lead forms."],
      },
      {
        title: "A save, integration or message fails",
        text: "Read the on-screen error first; it usually identifies a missing required value, invalid credential or delivery restriction.",
        steps: ["Preserve your entered text before refreshing.", "Check required fields and valid phone/email formats.", "For integrations, verify credentials have not expired and required provider setup is complete.", "For WhatsApp, confirm the template is approved and the recipient is eligible.", "Try once more; repeated sending can create duplicates."],
      },
      {
        title: "How to contact support or report a bug",
        text: "Use Contact Support for setup, account, billing and usage questions. Use Report a Bug when existing functionality does not work as designed.",
        steps: ["Describe what you tried, what happened and what you expected.", "Include the page, record type and approximate time, but never passwords or tokens.", "For a bug, use Help > Report a Bug so browser and screen details are included automatically.", "Send the prepared message through Gmail, Outlook or Copy Message to support@digidaraaiagents.com."],
      },
    ],
  },
];

const FAQS = [
  ["Why can another employee see a page that I cannot?", "Your accounts may have different roles, permissions or plan access. Ask an administrator to compare the assigned roles in Employees and Settings > Permissions."],
  ["Why did my new field or form not appear in Leads?", "Return to Settings > Fields and Forms, confirm the form contains the field, and select Publish lead forms. Then reload Leads and choose the correct form type."],
  ["Will deleting a form delete lead data?", "Not by default. In the confirmation, leave the data-deletion checkbox clear to remove only the form. Select it only when both the form and its associated data must be permanently removed."],
  ["Why does a deleted form return after refresh?", "The deletion was not persisted or published. Complete the confirmation, publish the configuration if shown and wait for the success message before refreshing."],
  ["Why can I not send a WhatsApp template?", "The WhatsApp integration may be incomplete, the template may still be under Meta review, or the recipient may not be eligible. Check Company & Integrations and the template status."],
  ["Why does a report total look wrong?", "Confirm the date range and filters, then inspect source records for missing or incorrect owner, stage, source, status or date values."],
  ["What should I do before enabling a workflow?", "Use a narrow trigger, verify conditions and action order, test with a non-critical record and ensure another workflow cannot create a loop."],
  ["How do new staff sign in?", "An administrator creates the employee, assigns a role and securely shares the workspace code and login details. The employee should change or protect their password and never share it."],
  ["Can support ask for my password or access token?", "No. Do not include passwords, app passwords, API tokens, payment-card data or one-time codes in a support request."],
  ["When should I report a bug?", "Report a bug after clearing filters, checking permissions and retrying once, when the CRM still behaves differently from the documented function. Include exact steps and the result."],
];

function GuideAction({ action }) {
  const [label, href] = action;
  if (/^https?:\/\//.test(href)) return <a href={href} target="_blank" rel="noreferrer">{label} <IconArrowRight size={16} /></a>;
  return <Link to={href}>{label} <IconArrowRight size={16} /></Link>;
}

function Article({ article }) {
  return <article className="help-article" id={article.id}>
    {article.title && <h3>{article.title}</h3>}
    {article.text && <p>{article.text}</p>}
    {article.steps && <ol>{article.steps.map((step) => <li key={step}>{step}</li>)}</ol>}
    {article.guideSections && <div className="help-campaign-guide">
      {article.guideSections.map((section) => <section key={section.title}>
        <h4>{section.title}</h4>
        <p>{section.summary}</p>
        <ol>{section.steps.map((step) => <li key={step}>{step}</li>)}</ol>
        {section.note && <div className="help-note"><IconBulb size={18} /><span><strong>Important:</strong> {section.note}</span></div>}
        {section.action && <GuideAction action={section.action} />}
      </section>)}
    </div>}
    {article.troubleshooting && <div className="help-campaign-troubleshooting"><h4>Campaign troubleshooting</h4>{article.troubleshooting.map(([problem, solution]) => <details key={problem}><summary>{problem}</summary><p>{solution}</p></details>)}</div>}
    {article.note && <div className="help-note"><IconBulb size={18} /><span><strong>Important:</strong> {article.note}</span></div>}
  </article>;
}

function LegacyHelpCenter() {
  const { user } = useAuth();
  const location = useLocation();
  const [query, setQuery] = useState("");
  const normalizedQuery = query.trim().toLowerCase();
  const sections = useMemo(() => {
    if (!normalizedQuery) return SECTIONS;
    return SECTIONS.map((section) => ({
      ...section,
      articles: section.articles.filter((article) => [section.title, section.summary, article.title, article.text, article.note, ...(article.steps || []), ...(article.guideSections || []).flatMap((guide) => [guide.title, guide.summary, guide.note, ...(guide.steps || [])]), ...(article.troubleshooting || []).flat()].join(" ").toLowerCase().includes(normalizedQuery)),
    })).filter((section) => section.articles.length);
  }, [normalizedQuery]);

  useEffect(() => {
    if (!location.hash) return;
    const target = document.getElementById(location.hash.slice(1));
    if (target) window.requestAnimationFrame(() => target.scrollIntoView({ behavior: "smooth", block: "start" }));
  }, [location.hash]);

  return <div className="page help-center-page">
    <section className="help-center-hero">
      <div>
        <span className="eyebrow">DigiDARA AI Powered CRM documentation</span>
        <h2>How can we help?</h2>
        <p>Complete guidance for {user?.tenant?.name || "your workspace"}: every main CRM area, administrator setup, staff workflows and common fixes.</p>
      </div>
      <IconBook2 size={52} />
      <label className="help-center-search">
        <IconSearch size={21} />
        <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search pages, buttons, forms, WhatsApp, permissions..." aria-label="Search CRM help" />
        {query && <button type="button" onClick={() => setQuery("")}>Clear</button>}
      </label>
    </section>

    <section className="help-role-grid" aria-label="Help by role">
      <div><IconShieldCheck size={23} /><span><strong>Administrators</strong>Set up the company, team, integrations, forms, automation, permissions and billing.</span></div>
      <div><IconUsers size={23} /><span><strong>Staff members</strong>Learn daily lead, customer, task, calendar and communication workflows.</span></div>
      <div><IconHelpCircle size={23} /><span><strong>When something fails</strong>Follow the troubleshooting checks, then send useful details to support.</span></div>
    </section>

    <div className="help-center-layout">
      <aside className="help-toc">
        <strong>On this page</strong>
        {SECTIONS.map((section) => <a key={section.id} href={`#${section.id}`}>{section.title}</a>)}
        <a href="#frequently-asked-questions">Frequently asked questions</a>
        <Link to="/contact-support"><IconLifebuoy size={17} />Contact support</Link>
      </aside>

      <main className="help-center-content">
        {sections.length ? sections.map((section) => <section className="help-section" id={section.id} key={section.id}>
          <header><span>{String(SECTIONS.findIndex((item) => item.id === section.id) + 1).padStart(2, "0")}</span><div><h2>{section.title}</h2><p>{section.summary}</p></div></header>
          <div className="help-articles">{section.articles.map((article) => <Article article={article} key={article.title} />)}</div>
        </section>) : <section className="help-no-results"><IconSearch size={32} /><h2>No documentation matched “{query}”</h2><p>Try a page name such as Leads, Forms, WhatsApp, Permissions or Billing.</p><button className="btn ghost" type="button" onClick={() => setQuery("")}>Show all help</button></section>}

        {!normalizedQuery && <section className="help-section help-faq" id="frequently-asked-questions">
          <header><span>FAQ</span><div><h2>Frequently asked questions</h2><p>Quick answers to the issues users most often face.</p></div></header>
          <div>{FAQS.map(([question, answer], index) => <details key={question} open={index === 0}><summary>{question}</summary><p>{answer}</p></details>)}</div>
        </section>}

        <section className="help-contact-card">
          <div><IconLifebuoy size={28} /><span><strong>Still need help?</strong>Tell the DigiDARA team what you tried and what happened.</span></div>
          <Link className="btn primary" to="/contact-support">Contact support <IconArrowRight size={17} /></Link>
        </section>
      </main>
    </div>
  </div>;
}

const SECTION_ICONS = [IconRocket, IconUsers, IconCalendarCheck, IconMessageCircle, IconRobot, IconChartBar, IconSettings];

function SectionIcon({ section, size = 27 }) {
  const index = SECTIONS.findIndex((item) => item.id === section.id);
  const Icon = SECTION_ICONS[index % SECTION_ICONS.length] || IconRocket;
  return <Icon size={size} />;
}

function HelpSearch({ query, setQuery, compact = false }) {
  return <label className={`help-center-search${compact ? " help-search-compact" : ""}`}>
    <IconSearch size={compact ? 20 : 24} />
    <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search all Help Center articles..." aria-label="Search all CRM help articles" />
    {query && <button type="button" onClick={() => setQuery("")}>Clear</button>}
  </label>;
}

function articleSearchText(section, article) {
  return [
    section.title,
    section.summary,
    article.title,
    article.text,
    article.note,
    ...(article.steps || []),
    ...(article.guideSections || []).flatMap((guide) => [guide.title, guide.summary, guide.note, ...(guide.steps || [])]),
    ...(article.troubleshooting || []).flat(),
  ].filter(Boolean).join(" ").toLowerCase();
}

export default function HelpCenter() {
  const location = useLocation();
  const [query, setQuery] = useState("");
  const normalizedQuery = query.trim().toLowerCase();
  const params = new URLSearchParams(location.search);
  const selectedSection = SECTIONS.find((section) => section.id === params.get("section"));
  const articleIndex = Number(params.get("article"));
  const selectedArticle = params.has("article") && Number.isInteger(articleIndex) ? selectedSection?.articles[articleIndex] : null;
  const searchResults = useMemo(() => {
    if (!normalizedQuery) return [];
    return SECTIONS.flatMap((section) => section.articles.map((article, index) => ({ section, article, index })))
      .filter(({ section, article }) => articleSearchText(section, article).includes(normalizedQuery));
  }, [normalizedQuery]);
  const visibleSections = useMemo(() => {
    if (!normalizedQuery) return SECTIONS;
    return SECTIONS.filter((section) => [
      section.title,
      section.summary,
      ...section.articles.flatMap((article) => [article.title, article.text]),
    ].join(" ").toLowerCase().includes(normalizedQuery));
  }, [normalizedQuery]);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [location.search]);

  if (normalizedQuery) return <div className="page help-center-page help-search-page">
    <Link className="help-back-link" to="/help-center" onClick={() => setQuery("")}><IconArrowLeft size={17} />All guides</Link>
    <HelpSearch query={query} setQuery={setQuery} compact />
    <header className="help-search-heading"><h1>Search results</h1><p>{searchResults.length} {searchResults.length === 1 ? "article" : "articles"} found for “{query.trim()}” across the entire Help Center.</p></header>
    {searchResults.length ? <section className="help-search-results" aria-label="Help Center search results">
      {searchResults.map(({ section, article, index }) => <Link key={`${section.id}-${article.title}`} to={`/help-center?section=${section.id}&article=${index}`} onClick={() => setQuery("")}>
        <span className="help-search-result-icon"><SectionIcon section={section} size={21} /></span>
        <span><small>{section.title}</small><strong>{article.title}</strong><p>{article.text}</p></span>
        <IconChevronRight size={21} />
      </Link>)}
    </section> : <section className="help-no-results"><IconSearch size={32} /><h2>No articles found</h2><p>Try a shorter term such as WhatsApp, Gmail, leads, tasks, permissions or billing.</p><button className="btn ghost" type="button" onClick={() => setQuery("")}>Clear search</button></section>}
  </div>;

  if (selectedArticle) return <div className="page help-center-page help-document-page">
    <HelpSearch query={query} setQuery={setQuery} compact />
    <nav className="help-breadcrumb" aria-label="Breadcrumb">
      <Link to="/help-center">All guides</Link><IconChevronRight size={16} />
      <Link to={`/help-center?section=${selectedSection.id}`}>{selectedSection.title}</Link><IconChevronRight size={16} />
      <span>{selectedArticle.title}</span>
    </nav>
    <div className="help-document-layout">
      <main className="help-document-main">
        <header><h1>{selectedArticle.title}</h1><p>{selectedArticle.text}</p></header>
        <Article article={{ ...selectedArticle, title: null, text: null }} />
        <nav className="help-document-pagination" aria-label="Guide navigation">
          {articleIndex > 0 ? <Link to={`/help-center?section=${selectedSection.id}&article=${articleIndex - 1}`}><IconArrowLeft size={18} /><span><small>Previous guide</small><strong>{selectedSection.articles[articleIndex - 1].title}</strong></span></Link> : <span />}
          {articleIndex < selectedSection.articles.length - 1 && <Link className="next" to={`/help-center?section=${selectedSection.id}&article=${articleIndex + 1}`}><span><small>Next guide</small><strong>{selectedSection.articles[articleIndex + 1].title}</strong></span><IconArrowRight size={18} /></Link>}
        </nav>
      </main>
      <aside className="help-document-aside">
        <strong>In this guide</strong><span>{selectedSection.title}</span>
        <Link to={`/help-center?section=${selectedSection.id}`}><IconArrowLeft size={16} />All articles</Link>
      </aside>
    </div>
  </div>;

  if (selectedSection) return <div className="page help-center-page help-collection-page">
    <Link className="help-back-link" to="/help-center"><IconArrowLeft size={17} />All guides</Link>
    <HelpSearch query={query} setQuery={setQuery} compact />
    <header className="help-collection-head">
      <span className="help-collection-icon"><SectionIcon section={selectedSection} size={30} /></span>
      <div><h1>{selectedSection.title}</h1><p>{selectedSection.summary}</p></div>
    </header>
    <section className="help-article-list" aria-label={`${selectedSection.title} articles`}>
      {selectedSection.articles.map((article, index) => <Link className={selectedSection.id === "getting-started" && index < 6 ? "help-setup-article" : ""} key={article.title} to={`/help-center?section=${selectedSection.id}&article=${index}`}>
        <span>{selectedSection.id === "getting-started" && index < 6 && <em>{index === 0 ? "START HERE" : `SETUP ${index}`}</em>}<strong>{article.title}</strong><small>{article.text}</small></span><IconChevronRight size={22} />
      </Link>)}
    </section>
  </div>;

  return <div className="page help-center-page help-home-page">
    <section className="help-home-hero">
      <h1>How can we help?</h1>
      <HelpSearch query={query} setQuery={setQuery} />
    </section>

    {visibleSections.length ? <section className="help-collection-grid" aria-label="CRM help categories">
      {visibleSections.map((section) => <Link key={section.id} to={`/help-center?section=${section.id}`}>
        <span className="help-collection-icon"><SectionIcon section={section} /></span>
        <span><strong>{section.title}</strong><small>{section.summary}</small></span>
        <IconArrowRight className="help-card-arrow" size={20} />
      </Link>)}
    </section> : <section className="help-no-results"><IconSearch size={32} /><h2>No articles found</h2><p>Try Leads, WhatsApp, Tasks, Settings or Billing.</p><button className="btn ghost" type="button" onClick={() => setQuery("")}>Clear search</button></section>}

    <section className="help-home-support">
      <span><IconLifebuoy size={22} /><strong>Can’t find what you need?</strong></span>
      <Link className="btn primary" to="/contact-support">Contact support <IconArrowRight size={17} /></Link>
    </section>
  </div>;
}
