# Builds MeMo.exe.
#   In the terminal:  powershell -ExecutionPolicy Bypass -File build.ps1 -Terminal
#   With a window:    powershell -ExecutionPolicy Bypass -STA -File build.ps1
# It works as a normal user or as administrator. Without a desktop it stays in the terminal.
# Keep this file ASCII: Windows PowerShell 5.1 reads it in the local code page.
param([switch]$Terminal)
$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$output = Join-Path $root 'dist\MeMo'
$logFile = Join-Path $env:TEMP 'memo-build.log'
$env:PYTHONUTF8 = '1'
$env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"
$version = (Select-String -Path (Join-Path $root 'memo\__init__.py') -Pattern '"(.+)"').Matches[0].Groups[1].Value

# Each step is one command line, run in the project folder.
$steps = @(
    @{ Title = 'Tools'; Note = 'uv, the Python manager'
       Command = 'where uv >nul 2>nul || powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" && uv --version' }
    @{ Title = 'Libraries'; Note = 'Python 3.12 and everything MeMo uses'
       Command = 'uv python install 3.12 && uv sync --python 3.12' }
    @{ Title = 'Tests'; Note = 'Check that the code works'
       Command = 'uv run pytest -q' }
    @{ Title = 'Program'; Note = 'Build MeMo.exe and let it test itself'
       Command = 'uv run --with pyinstaller python scripts\build_exe.py' }
)

# A running MeMo locks the files that are about to be replaced (this folder only).
function Close-RunningMeMo {
    Get-Process MeMo, python, pythonw -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -like (Join-Path $root '.venv\*') -or $_.Path -eq (Join-Path $output 'MeMo.exe') } |
        Stop-Process -Force -ErrorAction SilentlyContinue
}

# Run the steps one after another, their output straight into this terminal.
function Build-InTerminal {
    Write-Host "MeMo Builder, version $version" -ForegroundColor Cyan
    Close-RunningMeMo
    for ($i = 0; $i -lt $steps.Count; $i++) {
        Write-Host "`n[$($i + 1)/$($steps.Count)] $($steps[$i].Title): $($steps[$i].Note)" -ForegroundColor Cyan
        $info = New-Object Diagnostics.ProcessStartInfo
        $info.FileName = $env:ComSpec
        $info.Arguments = "/d /s /c `"$($steps[$i].Command)`""
        $info.WorkingDirectory = $root
        $info.UseShellExecute = $false
        $process = [Diagnostics.Process]::Start($info)
        $process.WaitForExit()
        if ($process.ExitCode -ne 0) {
            Write-Host "`n$($steps[$i].Title) failed. The reason is above." -ForegroundColor Red
            exit 1
        }
    }
    Write-Host "`nDone: $output\MeMo.exe" -ForegroundColor Green
}

# A window needs a desktop session and a single-threaded apartment.
$canShowWindow = [Environment]::UserInteractive -and -not $env:SSH_CONNECTION -and
    [Threading.Thread]::CurrentThread.GetApartmentState() -eq 'STA'
if (-not $Terminal -and $canShowWindow) {
    try {
        Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase
    } catch {
        $canShowWindow = $false  # for example Windows Server Core
    }
}
if ($Terminal -or -not $canShowWindow) {
    Build-InTerminal
    exit 0
}

[xml]$xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="MeMo Builder" Width="880" Height="600" MinWidth="720" MinHeight="500"
        WindowStartupLocation="CenterScreen" Background="#0B0D12" Foreground="#EEF1F8"
        FontFamily="Segoe UI" FontSize="14">
  <Window.Resources>
    <Style TargetType="Button">
      <Setter Property="Foreground" Value="#EEF1F8"/>
      <Setter Property="Background" Value="#1C2230"/>
      <Setter Property="Padding" Value="22,11"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="Face" Background="{TemplateBinding Background}" CornerRadius="12"
                    Padding="{TemplateBinding Padding}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Face" Property="Opacity" Value="0.85"/>
              </Trigger>
              <Trigger Property="IsEnabled" Value="False">
                <Setter TargetName="Face" Property="Opacity" Value="0.4"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
    <LinearGradientBrush x:Key="Accent" StartPoint="0,0" EndPoint="1,1">
      <GradientStop Color="#7C6CFF" Offset="0"/>
      <GradientStop Color="#22D3EE" Offset="1"/>
    </LinearGradientBrush>
  </Window.Resources>
  <Grid Margin="24">
    <Grid.RowDefinitions>
      <RowDefinition Height="Auto"/>
      <RowDefinition Height="Auto"/>
      <RowDefinition Height="*"/>
      <RowDefinition Height="Auto"/>
    </Grid.RowDefinitions>

    <StackPanel Orientation="Horizontal">
      <Image x:Name="Logo" Width="56" Height="56"/>
      <StackPanel Margin="14,0,0,0" VerticalAlignment="Center">
        <TextBlock Text="MeMo Builder" FontSize="22" FontWeight="SemiBold"/>
        <TextBlock x:Name="Version" Foreground="#8B93A7"/>
      </StackPanel>
    </StackPanel>

    <ProgressBar x:Name="Progress" Grid.Row="1" Height="6" Margin="0,20,0,20" Maximum="4"
                 Background="#1C2230" Foreground="{StaticResource Accent}" BorderThickness="0"/>

    <Grid Grid.Row="2">
      <Grid.ColumnDefinitions>
        <ColumnDefinition Width="260"/>
        <ColumnDefinition Width="*"/>
      </Grid.ColumnDefinitions>
      <StackPanel x:Name="Steps" Margin="0,0,16,0"/>
      <Border Grid.Column="1" Background="#141821" BorderBrush="#262D3D" BorderThickness="1"
              CornerRadius="14" Padding="10">
        <TextBox x:Name="Log" IsReadOnly="True" Background="Transparent" BorderThickness="0"
                 Foreground="#B8C0D4" FontFamily="Consolas" FontSize="12" TextWrapping="Wrap"
                 VerticalScrollBarVisibility="Auto"/>
      </Border>
    </Grid>

    <DockPanel Grid.Row="3" Margin="0,20,0,0" LastChildFill="True">
      <Button x:Name="Start" DockPanel.Dock="Right" Content="Build MeMo"
              Background="{StaticResource Accent}" FontWeight="SemiBold"/>
      <Button x:Name="Open" DockPanel.Dock="Right" Content="Open folder" Margin="0,0,10,0"
              IsEnabled="False"/>
      <TextBlock x:Name="Status" VerticalAlignment="Center" Foreground="#8B93A7"
                 TextWrapping="Wrap" Margin="0,0,12,0"/>
    </DockPanel>
  </Grid>
</Window>
'@

$window = [Windows.Markup.XamlReader]::Load((New-Object System.Xml.XmlNodeReader $xaml))
$ui = @{}
foreach ($name in 'Logo', 'Version', 'Progress', 'Steps', 'Log', 'Start', 'Open', 'Status') {
    $ui[$name] = $window.FindName($name)
}
$icon = [Windows.Media.Imaging.BitmapFrame]::Create([Uri](Join-Path $root 'memo\ui\icon.ico'))
$window.Icon = $icon
$ui.Logo.Source = [Windows.Media.Imaging.BitmapFrame]::Create([Uri](Join-Path $root 'memo\ui\icon.png'))
$ui.Version.Text = "Version $version"
$ui.Status.Text = 'Needs an internet connection. The first build takes several minutes.'
$brush = New-Object Windows.Media.BrushConverter

$marks = @()
foreach ($step in $steps) {
    $mark = New-Object Windows.Controls.TextBlock
    $mark.Width = 28
    $mark.FontSize = 18
    $mark.VerticalAlignment = 'Center'
    $title = New-Object Windows.Controls.TextBlock
    $title.Text = $step.Title
    $title.FontWeight = 'SemiBold'
    $note = New-Object Windows.Controls.TextBlock
    $note.Text = $step.Note
    $note.FontSize = 12
    $note.TextWrapping = 'Wrap'
    $note.Width = 180
    $note.Foreground = $brush.ConvertFromString('#8B93A7')
    $words = New-Object Windows.Controls.StackPanel
    [void]$words.Children.Add($title)
    [void]$words.Children.Add($note)
    $line = New-Object Windows.Controls.StackPanel
    $line.Orientation = 'Horizontal'
    [void]$line.Children.Add($mark)
    [void]$line.Children.Add($words)
    $card = New-Object Windows.Controls.Border
    $card.Child = $line
    $card.CornerRadius = 12
    $card.Padding = '12,10'
    $card.Margin = '0,0,0,8'
    $card.Background = $brush.ConvertFromString('#141821')
    [void]$ui.Steps.Children.Add($card)
    $marks += $mark
}

# Waiting, running, done, failed.
$looks = @{
    wait = @([string][char]0x25CB, '#8B93A7')
    run  = @([string][char]0x25CF, '#22D3EE')
    done = @([string][char]0x2713, '#34D399')
    fail = @([string][char]0x2717, '#FB7185')
}
function Set-Mark($index, $state) {
    $marks[$index].Text = $looks[$state][0]
    $marks[$index].Foreground = $brush.ConvertFromString($looks[$state][1])
}
0..($steps.Count - 1) | ForEach-Object { Set-Mark $_ 'wait' }

$script:index = 0
$script:process = $null
$script:read = 0

function Start-Step {
    Set-Mark $script:index 'run'
    $ui.Status.Text = "Step $($script:index + 1) of $($steps.Count): $($steps[$script:index].Title)"
    Set-Content -Path $logFile -Value '' -NoNewline
    $script:read = 0
    $info = New-Object Diagnostics.ProcessStartInfo
    $info.FileName = $env:ComSpec
    $info.Arguments = "/d /s /c `"($($steps[$script:index].Command)) > `"$logFile`" 2>&1`""
    $info.WorkingDirectory = $root
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $script:process = [Diagnostics.Process]::Start($info)
}

# Show what the running step has written since the last look.
function Read-Log {
    $stream = [IO.File]::Open($logFile, 'Open', 'Read', 'ReadWrite')
    try {
        [void]$stream.Seek($script:read, 'Begin')
        $text = (New-Object IO.StreamReader($stream, [Text.Encoding]::UTF8)).ReadToEnd()
        $script:read = $stream.Length
    } finally {
        $stream.Close()
    }
    if ($text) {
        $ui.Log.AppendText($text)
        $ui.Log.ScrollToEnd()
    }
}

function Stop-Build($message) {
    $timer.Stop()
    $script:process = $null
    $ui.Status.Text = $message
    $ui.Start.IsEnabled = $true
}

$timer = New-Object Windows.Threading.DispatcherTimer
$timer.Interval = [TimeSpan]::FromMilliseconds(250)
$timer.Add_Tick({
    try {
        $finished = $script:process.HasExited
        Read-Log
        if (-not $finished) { return }
        if ($script:process.ExitCode -ne 0) {
            Set-Mark $script:index 'fail'
            Stop-Build "$($steps[$script:index].Title) failed. The reason is at the end of the log."
            $ui.Start.Content = 'Try again'
            return
        }
        Set-Mark $script:index 'done'
        $script:index++
        $ui.Progress.Value = $script:index
        if ($script:index -lt $steps.Count) {
            Start-Step
            return
        }
        Stop-Build "Done: $output\MeMo.exe"
        $ui.Start.Content = 'Build again'
        $ui.Open.IsEnabled = $true
    } catch {
        Stop-Build "The build stopped: $_"
    }
})

$ui.Start.Add_Click({
    try {
        $ui.Start.IsEnabled = $false
        $ui.Open.IsEnabled = $false
        $ui.Log.Clear()
        $ui.Progress.Value = 0
        0..($steps.Count - 1) | ForEach-Object { Set-Mark $_ 'wait' }
        $script:index = 0
        Close-RunningMeMo
        Start-Step
        $timer.Start()
    } catch {
        Stop-Build "The build could not start: $_"
    }
})

$ui.Open.Add_Click({ Start-Process explorer.exe "/select,`"$output\MeMo.exe`"" })

$window.Add_Closing({
    if ($script:process -and -not $script:process.HasExited) {
        & taskkill.exe /F /T /PID $script:process.Id | Out-Null
    }
})

# The window loaded, so the black console behind it is no longer needed.
$native = Add-Type -Name Console -Namespace Builder -PassThru -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern System.IntPtr GetConsoleWindow();
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr window, int command);
'@
[void]$native::ShowWindow($native::GetConsoleWindow(), 0)

[void]$window.ShowDialog()
