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
    @{ Title = 'Tools'; Seconds = 8; Note = 'uv, the Python manager'
       Command = 'where uv >nul 2>nul || powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" && uv --version' }
    @{ Title = 'Libraries'; Seconds = 60; Note = 'Python 3.12 and everything MeMo uses'
       Command = 'uv python install 3.12 && uv sync --python 3.12' }
    @{ Title = 'Tests'; Seconds = 10; Note = 'Check that the code works'
       Command = 'uv run pytest -q' }
    @{ Title = 'Program'; Seconds = 120; Note = 'Build MeMo.exe and let it test itself'
       Command = 'uv run --with pyinstaller python scripts\build_exe.py' }
)

# A running MeMo locks the files that are about to be replaced (this folder only).
function Close-RunningMeMo {
    Get-Process MeMo, python, pythonw -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -like (Join-Path $root '.venv\*') -or $_.Path -eq (Join-Path $output 'MeMo.exe') } |
        Stop-Process -Force -ErrorAction SilentlyContinue
}

# Start one step; everything it prints goes to the log, not to the screen.
function Start-Command($command) {
    $info = New-Object Diagnostics.ProcessStartInfo
    $info.FileName = $env:ComSpec
    $info.Arguments = "/d /s /c `"($command) >> `"$logFile`" 2>&1`""
    $info.WorkingDirectory = $root
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    [Diagnostics.Process]::Start($info)
}

# How far the whole build is, in percent. Inside a step it only creeps: tools do not say.
function Get-Percent($index, $seconds) {
    $within = [Math]::Min(95, 100 * $seconds / ($seconds + $steps[$index].Seconds))
    [int][Math]::Floor((100 * $index + $within) / $steps.Count)
}

function Format-Clock($span) { '{0:00}:{1:00}' -f [Math]::Floor($span.TotalMinutes), $span.Seconds }

# One line, redrawn in place: spinner, title, a bar with a moving light, percent and time.
function Show-Line($frame, $index, $span) {
    $percent = Get-Percent $index $span.TotalSeconds
    # Narrower than the window: a wrapped line cannot be redrawn.
    $columns = [Console]::WindowWidth
    if ($columns -lt 34) {
        Write-Host -NoNewline "`r$percent%  "
        return
    }
    $width = [Math]::Max(0, [Math]::Min(24, $columns - 35))
    $filled = [int][Math]::Floor($percent * $width / 100)
    $light = $frame % ($filled + 1)
    $before = [Math]::Min($light, $filled)
    Write-Host -NoNewline "`r  $(('|', '/', '-', '\')[$frame % 4]) " -ForegroundColor Cyan
    Write-Host -NoNewline ('{0,-16} ' -f $steps[$index].Title)
    Write-Host -NoNewline ([string][char]0x2588 * $before) -ForegroundColor Magenta
    if ($light -lt $filled) {
        Write-Host -NoNewline ([string][char]0x2588) -ForegroundColor White
        Write-Host -NoNewline ([string][char]0x2588 * ($filled - $light - 1)) -ForegroundColor Cyan
    }
    Write-Host -NoNewline ([string][char]0x2591 * ($width - $filled)) -ForegroundColor DarkGray
    Write-Host -NoNewline (' {0,3}%  {1}  ' -f $percent, (Format-Clock $span)) -ForegroundColor Gray
}

# Run the steps one after another, showing progress only.
function Build-InTerminal {
    [Console]::OutputEncoding = [Text.Encoding]::UTF8
    # Other hosts, such as PowerShell ISE, cannot redraw a line: they get one line per step.
    $animate = $Host.Name -eq 'ConsoleHost' -and -not [Console]::IsOutputRedirected
    Set-Content -Path $logFile -Value '' -NoNewline
    $block = [string][char]0x2588
    $top = [string][char]0x2580
    $low = [string][char]0x2584
    Write-Host ''
    Write-Host "  $block$top$low$top$block $block$top$top $block$top$low$top$block $block$top$block" -ForegroundColor Magenta
    Write-Host "  $block $top $block $block$block$low $block $top $block $block$low$block" -ForegroundColor Cyan
    Write-Host "  Builder, version $version`n" -ForegroundColor DarkGray
    Close-RunningMeMo
    $total = [Diagnostics.Stopwatch]::StartNew()
    for ($i = 0; $i -lt $steps.Count; $i++) {
        $watch = [Diagnostics.Stopwatch]::StartNew()
        $process = Start-Command $steps[$i].Command
        $frame = 0
        try {
            while (-not $process.WaitForExit(100)) {
                if ($animate) { Show-Line $frame $i $watch.Elapsed; $frame++ }
            }
        } finally {
            # Ctrl+C: the hidden step must not go on by itself.
            if (-not $process.HasExited) { & taskkill.exe /F /T /PID $process.Id | Out-Null }
        }
        if ($animate) { Write-Host -NoNewline "`r$(' ' * [Math]::Max(0, [Console]::WindowWidth - 1))`r" }
        if ($process.ExitCode -ne 0) {
            Write-Host "  X $($steps[$i].Title) failed.`n" -ForegroundColor Red
            Get-Content $logFile -Tail 5 | ForEach-Object { Write-Host "    $_" -ForegroundColor DarkGray }
            Write-Host "`n  Full log: $logFile"
            exit 1
        }
        Write-Host -NoNewline "  $([char]0x221A) " -ForegroundColor Green
        Write-Host -NoNewline ('{0,-16} ' -f $steps[$i].Title)
        Write-Host (Format-Clock $watch.Elapsed) -ForegroundColor DarkGray
    }
    Write-Host "`n  $([char]0x221A) MeMo is ready  in $(Format-Clock $total.Elapsed)" -ForegroundColor Green
    Write-Host "  $output\MeMo.exe`n"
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
              CornerRadius="14" Padding="16">
        <StackPanel VerticalAlignment="Center" HorizontalAlignment="Center">
          <Grid Width="200" Height="200">
            <Ellipse Stroke="#1C2230" StrokeThickness="8"/>
            <Ellipse x:Name="Spinner" Stroke="{StaticResource Accent}" StrokeThickness="8"
                     StrokeDashArray="19 56.4" StrokeDashCap="Round" RenderTransformOrigin="0.5,0.5">
              <Ellipse.RenderTransform><RotateTransform/></Ellipse.RenderTransform>
            </Ellipse>
            <TextBlock x:Name="Percent" Text="0%" FontSize="42" FontWeight="SemiBold"
                       HorizontalAlignment="Center" VerticalAlignment="Center"/>
          </Grid>
          <TextBlock x:Name="Stage" Text="Ready to build" FontSize="18" Margin="0,18,0,0"
                     HorizontalAlignment="Center"/>
          <StackPanel x:Name="Wave" Orientation="Horizontal" Height="36" Margin="0,14,0,8"
                      HorizontalAlignment="Center"/>
          <TextBlock x:Name="Elapsed" Foreground="#8B93A7" HorizontalAlignment="Center"/>
        </StackPanel>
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
foreach ($name in 'Logo', 'Version', 'Progress', 'Steps', 'Spinner', 'Percent', 'Stage', 'Wave', 'Elapsed', 'Start', 'Open', 'Status') {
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

# The voice wave under the ring.
$bars = @()
foreach ($i in 0..20) {
    $bar = New-Object Windows.Shapes.Rectangle
    $bar.Width = 5
    $bar.Height = 36
    $bar.RadiusX = 2.5
    $bar.RadiusY = 2.5
    $bar.Margin = '2,0'
    $bar.Fill = $window.FindResource('Accent')
    $bar.RenderTransformOrigin = '0.5,0.5'
    $bar.RenderTransform = New-Object Windows.Media.ScaleTransform(1, 0.15)
    [void]$ui.Wave.Children.Add($bar)
    $bars += $bar
}

function New-Loop($from, $to, $seconds, $delay) {
    $loop = New-Object Windows.Media.Animation.DoubleAnimation($from, $to, [Windows.Duration][TimeSpan]::FromSeconds($seconds))
    $loop.RepeatBehavior = [Windows.Media.Animation.RepeatBehavior]::Forever
    $loop.BeginTime = [TimeSpan]::FromSeconds($delay)
    $loop
}

function Set-Motion($on) {
    $turn = $null
    if ($on) { $turn = New-Loop 0 360 1.4 0 }
    $ui.Spinner.RenderTransform.BeginAnimation([Windows.Media.RotateTransform]::AngleProperty, $turn)
    for ($i = 0; $i -lt $bars.Count; $i++) {
        $move = $null
        if ($on) {
            $move = New-Loop 0.15 1 0.5 (($i * 7 % 11) / 20)
            $move.AutoReverse = $true
        }
        $bars[$i].RenderTransform.BeginAnimation([Windows.Media.ScaleTransform]::ScaleYProperty, $move)
    }
}

$script:index = 0
$script:process = $null
$script:failed = $false
$script:watch = $null
$script:total = $null

function Start-Step {
    Set-Mark $script:index 'run'
    $ui.Stage.Text = $steps[$script:index].Note
    $ui.Status.Text = "Step $($script:index + 1) of $($steps.Count): $($steps[$script:index].Title)"
    $script:watch = [Diagnostics.Stopwatch]::StartNew()
    $script:process = Start-Command $steps[$script:index].Command
}

function Show-Progress($percent) {
    $ui.Percent.Text = "$percent%"
    $ui.Progress.Value = $percent * $steps.Count / 100
}

function Stop-Build($message) {
    $timer.Stop()
    Set-Motion $false
    $script:process = $null
    $ui.Status.Text = $message
    $ui.Start.IsEnabled = $true
}

function Stop-Failed($title, $message) {
    $script:failed = $true
    $ui.Stage.Text = $title
    Stop-Build $message
    $ui.Start.Content = 'Try again'
    $ui.Open.Content = 'Open log'
    $ui.Open.IsEnabled = $true
}

$timer = New-Object Windows.Threading.DispatcherTimer
$timer.Interval = [TimeSpan]::FromMilliseconds(250)
$timer.Add_Tick({
    try {
        $ui.Elapsed.Text = Format-Clock $script:total.Elapsed
        if (-not $script:process.HasExited) {
            Show-Progress (Get-Percent $script:index $script:watch.Elapsed.TotalSeconds)
            return
        }
        if ($script:process.ExitCode -ne 0) {
            Set-Mark $script:index 'fail'
            Stop-Failed "$($steps[$script:index].Title) failed" 'The reason is at the end of the log.'
            return
        }
        Set-Mark $script:index 'done'
        $script:index++
        Show-Progress ([int](100 * $script:index / $steps.Count))
        if ($script:index -lt $steps.Count) {
            Start-Step
            return
        }
        $ui.Stage.Text = 'MeMo is ready'
        Stop-Build "Done: $output\MeMo.exe"
        $ui.Start.Content = 'Build again'
        $ui.Open.IsEnabled = $true
    } catch {
        Stop-Failed 'The build stopped' "$_"
    }
})

$ui.Start.Add_Click({
    try {
        $ui.Start.IsEnabled = $false
        $ui.Open.IsEnabled = $false
        $ui.Open.Content = 'Open folder'
        $script:failed = $false
        Show-Progress 0
        0..($steps.Count - 1) | ForEach-Object { Set-Mark $_ 'wait' }
        $script:index = 0
        Close-RunningMeMo
        Set-Content -Path $logFile -Value '' -NoNewline
        $script:total = [Diagnostics.Stopwatch]::StartNew()
        Set-Motion $true
        Start-Step
        $timer.Start()
    } catch {
        Stop-Failed 'The build could not start' "$_"
    }
})

$ui.Open.Add_Click({
    if ($script:failed) { Start-Process notepad.exe "`"$logFile`"" }
    else { Start-Process explorer.exe "/select,`"$output\MeMo.exe`"" }
})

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
