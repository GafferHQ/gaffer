//////////////////////////////////////////////////////////////////////////
//
//  Copyright (c) 2026, Lucien Fostier. All rights reserved.
//
//  Redistribution and use in source and binary forms, with or without
//  modification, are permitted provided that the following conditions are
//  met:
//
//     * Redistributions of source code must retain the above copyright
//       notice, this list of conditions and the following disclaimer.
//
//     * Redistributions in binary form must reproduce the above copyright
//       notice, this list of conditions and the following disclaimer in the
//       documentation and/or other materials provided with the distribution.
//
//     * Neither the name of Image Engine Design nor the names of any
//       other contributors to this software may be used to endorse or
//       promote products derived from this software without specific prior
//       written permission.
//
//  THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS
//  IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
//  THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
//  PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR
//  CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
//  EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
//  PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
//  PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
//  LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
//  NONINFRINGEMENT) OR OTHERWISE ARISING IN ANY WAY OUT OF THE USE OF THIS
//  SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
//
//////////////////////////////////////////////////////////////////////////

#pragma once

#include "GafferOFX/EffectImageInstance.h"
#include "GafferOFX/Export.h"

#include "IECore/BoxOps.h"
#include "ImathBox.h"

#include "HostSupport/ofxhClip.h"

#include "ofxPixels.h"

#include <map>
#include <mutex>

namespace GafferOFX
{
	class ClipInstance;

	class Image : public OFX::Host::ImageEffect::Image
	{
		protected :

			// The raw float buffer. This is RGBA-interleaved (four floats
			// per pixel) for `RGB` clips and single-channel for `Alpha`
			// (mask) clips.
			std::unique_ptr<float[]> m_data;
			int m_components = 4;

		public :

			explicit Image( ClipInstance &clip, OfxTime t, int view = 0, const OfxRectI *bounds = nullptr, const OfxRectD *regionOfDefinition = nullptr );
			OfxRGBAColourF* pixel( int x, int y ) const;
			float* alphaPixel( int x, int y ) const;
			~Image();
	};

	class ClipInstance : public OFX::Host::ImageEffect::ClipInstance
	{
		protected :

			GafferOFX::EffectImageInstance*	m_effect;
			std::string	m_name;
			std::string m_plugName;

		public :

			ClipInstance(
				GafferOFX::EffectImageInstance* effect,
				OFX::Host::ImageEffect::ClipDescriptor* desc
			);

			~ClipInstance();
			Image* getOutputImage();

			void setPlugName( const std::string &name ) { m_plugName = name; }
			const std::string &plugName() const { return m_plugName; }

			// The bit depth we report to the plugin, always `float`.
			const std::string &getUnmappedBitDepth() const override;

			// The unmapped components we report to the plugin, always RGBA.
			const std::string &getUnmappedComponents() const override;

			// The premultiplication we report to the plugin, always
			// premultiplied.
			const std::string &getPremult() const override;

			// The project pixel aspect ratio, from the effect instance.
			double getAspectRatio() const override;

			// The frame rate from the current context, defaulting to 24.
			double getFrameRate() const override;

			// The script frame range, defaulting to 1-100.
			void getFrameRange(double &startFrame, double &endFrame) const override;

			// The field order we report to the plugin, always unfielded.
			const std::string &getFieldOrder() const override;

			// Output is always connected. Inputs follow their Gaffer plug.
			bool getConnected() const override;

			// The same frame rate as the mapped value.
			double getUnmappedFrameRate() const override;

			// The same frame range as the mapped value.
			void getUnmappedFrameRange(double &unmappedStartFrame, double &unmappedEndFrame) const override;

			// Images sample at discrete frames only.
			bool getContinuousSamples() const override;

			// Fetches the clip image at `time`, optionally restricted to
			// `optionalBounds`.
			OFX::Host::ImageEffect::Image* getImage(OfxTime time, const OfxRectD *optionalBounds) override;

			// Returns the region of definition. For Output this is the
			// project size; for inputs it is the mapped plug data window.
			OfxRectD getRegionOfDefinition(OfxTime time) const override;

	};

} // namespace GafferOFX
