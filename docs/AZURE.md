# Azure lab

NEXUS stays on the laptop. This is an optional inventory reader for a single personal subscription. It does not host NEXUS in Azure, create a lab environment, activate paid services or measure billing.

## Start offline

Select Azure lab → Try practice lab. The sample has seven fictional resources in two groups and two regions. Review the compute, disk, IP address, storage and logging prompts. Answer the question about shutting down a VM. Export summary creates a local text report marked synthetic. Draft review tasks opens an editable task plan. Confirming that plan saves ordinary local tasks, which can also appear on your paired phone. No task runs an Azure command.

## Optional live review on Windows

1. Only use an account and subscription you are authorized to read. Skip this section to stay offline. Never supply a password, sign-in code, token or API key in NEXUS.
2. If needed, follow Microsoft's Azure CLI installation instructions for Windows. Use the normal Program Files installation. NEXUS does not install the CLI automatically. Open a new PowerShell window after installation.
3. In PowerShell run `az login` and complete the Microsoft sign-in. Select the intended subscription. Check it using `az account show --query name --output tsv`. Do not post command output publicly.
4. In the NEXUS desktop sidebar select Azure lab → Check Azure account. Confirm the account check. Verify the displayed subscription name and ID suffix. Cancel if unexpected. Within two minutes click Read inventory once. The app rechecks the current subscription and tenant and pins the list request to the confirmed subscription.
5. Review the counts. Clear view clears dashboard output. To sign out of the CLI separately use `az logout` in PowerShell when appropriate. The CLI session may be shared with your other local tools.

## What is included

The app runs only fixed Azure CLI account show and resource list operations. It requests a subscription summary, then projects resource group, type and location for resources visible to your account. It counts only groups represented by returned resources. Resource types, regions and counts are displayed and can be exported. The signed-in CLI may retain its own session and diagnostic data. NEXUS does not save the inventory to SQLite. Audit events include the operation and time. No AI provider or phone endpoint receives the inventory. Exported files and explicitly saved tasks persist after clearing.

A practice report is suitable for a portfolio when labeled synthetic. Review real reports before sharing. Even aggregate counts can reveal information about your environment.

## Zero-cost boundary

Practice requires no subscription. No paid upgrade is required for this feature. Live review requires existing read permissions and an enabled public Azure subscription. Inventory cannot establish remaining free allowances, exact costs, billing status, power state, attached disks or eligibility for credits. Review costs and usage in the Azure portal. Do not upgrade your subscription for this exercise. Resources outside this view can still incur charges.

## Troubleshooting

- If the CLI is missing or installed at a custom path, practice mode still works. NEXUS checks the Microsoft SDKs Azure CLI2 wbin directory under Program Files.
- If the session expired, sign in again outside NEXUS. Confirm the current selection. An expired or changed selection requires a fresh check. Only one pending confirmation is supported.
- An empty list may mean the subscription is empty or that the account has limited visibility. Do not raise permissions or enable paid services for this exercise.
- Each CLI command has a 45-second timeout. The dashboard is designed for at most 5,000 resources. It does not refresh automatically.

## Microsoft documentation

- [Install Azure CLI on Windows](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli-windows)
- [Interactive sign-in](https://learn.microsoft.com/en-us/cli/azure/authenticate-azure-cli-interactively)
- [Account commands](https://learn.microsoft.com/en-us/cli/azure/account)
- [Resource list](https://learn.microsoft.com/en-us/cli/azure/resource#az-resource-list)
- [Azure free account FAQ](https://azure.microsoft.com/en-us/free/free-account-faq/)
